from contextlib import closing
import hashlib
from sqlite3 import IntegrityError, connect
import unittest


def stable_hash64(key: str) -> int:
    return int.from_bytes(hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest(), "big")


class SimulatedPostgresCluster:
    def __init__(self, standbys=("s1", "s2"), mode="semi_sync_quorum", quorum_k=1, commit_level="on"):
        self.mode = mode
        self.quorum_k = quorum_k
        self.commit_level = commit_level
        self.now_ms = 0
        self.primary_lsn = 100
        self.primary_seq = 1000
        self.primary_wal = []
        self.primary_rows = {}
        self.standbys = {
            name: {"up": True, "flushed_lsn": 100, "replayed_lsn": 100, "rows": {}, "seq": 1000}
            for name in standbys
        }
        self.lease_ttl_ms = 30_000
        self.watchdog_margin_ms = 5_000
        self.dcs_reachable_from_primary = True
        self.lease_expires_at_ms = 30_000
        self.watchdog_expires_at_ms = 25_000
        self.primary_fenced = False
        self.open_write_conns = 3
        self.promoted_leader = "primary"

    def refresh_leader_lease(self):
        if self.primary_fenced:
            return False
        if self.now_ms >= self.watchdog_expires_at_ms:
            self.primary_fenced = True
            self.open_write_conns = 0
            return False
        if self.dcs_reachable_from_primary and self.now_ms < self.lease_expires_at_ms:
            self.lease_expires_at_ms = self.now_ms + self.lease_ttl_ms
            self.watchdog_expires_at_ms = self.lease_expires_at_ms - self.watchdog_margin_ms
            return True
        return False

    def promote_standby(self, candidates=None, enforce_lease=True):
        if enforce_lease and self.now_ms < self.lease_expires_at_ms:
            raise RuntimeError("DCS_LEASE_ACTIVE: cannot promote standby before leader lease expires")
        names = list(self.standbys.keys()) if candidates is None else list(candidates)
        available = [n for n in names if self.standbys[n]["up"]]
        if not available:
            raise RuntimeError("NO_HEALTHY_STANDBY")
        winner = max(available, key=lambda n: self.standbys[n]["flushed_lsn"])
        self.replay_on_standby(winner, self.standbys[winner]["flushed_lsn"])
        self.promoted_leader = winner
        return winner

    def write(self, key: str, value, use_uuid_id: str = None, enforce_fence: bool = True, target: str = "active"):
        deepcopy_val = list(value) if isinstance(value, list) else dict(value) if isinstance(value, dict) else value
        dest = self.promoted_leader if target == "active" else target

        if dest != "primary":
            sb = self.standbys[dest]
            sb["replayed_lsn"] += 10
            sb["flushed_lsn"] = sb["replayed_lsn"]
            sb["seq"] += 1
            row_id = use_uuid_id if use_uuid_id is not None else str(sb["seq"])
            sb["rows"][key] = (row_id, deepcopy_val, sb["replayed_lsn"])
            return {"committed": True, "leader": dest, "lsn": sb["replayed_lsn"], "id": row_id}

        if enforce_fence:
            self.refresh_leader_lease()
            if self.primary_fenced:
                raise RuntimeError("READ_ONLY_FENCED: old primary lost DCS lease / watchdog")

        healthy = [s for s in self.standbys.values() if s["up"]]
        if self.mode == "full_sync" and len(healthy) < len(self.standbys):
            return {"committed": False, "reason": "full_sync_stalled_on_one_standby"}
        if self.mode == "semi_sync_quorum" and len(healthy) < self.quorum_k:
            return {"committed": False, "reason": "quorum_unavailable_no_silent_async_downgrade"}

        self.primary_lsn += 10
        self.primary_seq += 1
        row_id = use_uuid_id if use_uuid_id is not None else str(self.primary_seq)
        record = (self.primary_lsn, key, row_id, deepcopy_val)
        self.primary_wal.append(record)
        self.primary_rows[key] = (row_id, deepcopy_val, self.primary_lsn)

        if self.mode in ("semi_sync_quorum", "full_sync"):
            targets = healthy if self.mode == "full_sync" else healthy[: self.quorum_k]
            for sb in targets:
                sb["flushed_lsn"] = self.primary_lsn
                if self.commit_level == "remote_apply":
                    sb["replayed_lsn"] = self.primary_lsn
                    sb["rows"][key] = (row_id, deepcopy_val, self.primary_lsn)
                    sb["seq"] = max(sb["seq"], self.primary_seq)

        return {"committed": True, "leader": "primary", "lsn": self.primary_lsn, "id": row_id}

    def replay_on_standby(self, name: str, up_to_lsn: int = None):
        sb = self.standbys[name]
        limit = self.primary_lsn if up_to_lsn is None else up_to_lsn
        for lsn, key, row_id, val in self.primary_wal:
            if sb["replayed_lsn"] < lsn <= limit:
                sb["flushed_lsn"] = max(sb["flushed_lsn"], lsn)
                sb["replayed_lsn"] = lsn
                sb["rows"][key] = (row_id, val, lsn)
                if row_id.isdigit():
                    sb["seq"] = max(sb["seq"], int(row_id))


class ConsistentHashRing:
    def __init__(self, nodes, vnodes=150):
        self.vnodes = vnodes
        self.nodes = set()
        self.ring = []
        for node in nodes:
            self.add_node(node)

    def add_node(self, node: str):
        if node in self.nodes:
            return
        self.nodes.add(node)
        for v in range(self.vnodes):
            tok = stable_hash64(f"{node}#vnode-{v}")
            self.ring.append((tok, node))
        self.ring.sort()

    def owner(self, key: str) -> str:
        if not self.ring:
            raise ValueError("ConsistentHashRing has no nodes")
        h = stable_hash64(key)
        lo, hi = 0, len(self.ring)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.ring[mid][0] < h:
                lo = mid + 1
            else:
                hi = mid
        return self.ring[lo % len(self.ring)][1]


class ReplicationAndShardingTest(unittest.TestCase):
    def test_replication_modes_async_semisync_quorum_fullsync_and_remote_apply(self):
        async_cluster = SimulatedPostgresCluster(standbys=("s1", "s2"), mode="async")
        async_cluster.standbys["s1"]["up"] = False
        async_cluster.standbys["s2"]["up"] = False
        res_async = async_cluster.write("org:0", "v0")
        self.assertTrue(res_async["committed"])
        self.assertLess(async_cluster.standbys["s1"]["flushed_lsn"], res_async["lsn"])

        full_sync = SimulatedPostgresCluster(standbys=("s1", "s2"), mode="full_sync")
        full_sync.standbys["s2"]["up"] = False
        res_full = full_sync.write("org:1", "v1")
        self.assertFalse(res_full["committed"])

        semi_on = SimulatedPostgresCluster(standbys=("s1", "s2"), mode="semi_sync_quorum", quorum_k=1, commit_level="on")
        semi_on.standbys["s2"]["up"] = False
        res_semi = semi_on.write("org:1", "v1")
        self.assertTrue(res_semi["committed"])
        self.assertEqual(semi_on.standbys["s1"]["flushed_lsn"], res_semi["lsn"])
        self.assertLess(semi_on.standbys["s1"]["replayed_lsn"], res_semi["lsn"])
        self.assertNotIn("org:1", semi_on.standbys["s1"]["rows"])

        semi_on.standbys["s1"]["up"] = False
        self.assertFalse(semi_on.write("org:2", "v2")["committed"])

        semi_apply = SimulatedPostgresCluster(
            standbys=("s1", "s2"), mode="semi_sync_quorum", quorum_k=1, commit_level="remote_apply"
        )
        semi_apply.standbys["s2"]["up"] = False
        res_apply = semi_apply.write("org:1", "v1")
        self.assertTrue(res_apply["committed"])
        self.assertEqual(semi_apply.standbys["s1"]["replayed_lsn"], res_apply["lsn"])
        self.assertEqual(semi_apply.standbys["s1"]["rows"]["org:1"][1], "v1")

    def test_read_your_own_writes_sticky_window_failure_vs_postgres_lsn_routing(self):
        cluster = SimulatedPostgresCluster(standbys=("s1", "s2"), mode="async")
        w0 = cluster.write("profile:u1", "avatar-old")
        cluster.replay_on_standby("s1", w0["lsn"])
        cluster.replay_on_standby("s2", w0["lsn"])

        cluster.now_ms = 1_000
        w1 = cluster.write("profile:u1", "avatar-new")
        commit_lsn, wrote_at_ms = w1["lsn"], cluster.now_ms
        cluster.now_ms = 7_500

        def read_heuristic_sticky(sticky_ms=5_000):
            if (cluster.now_ms - wrote_at_ms) <= sticky_ms:
                return cluster.primary_rows["profile:u1"][1]
            return cluster.standbys["s1"]["rows"]["profile:u1"][1]

        def read_lsn_tracked(min_lsn: int):
            for sb in cluster.standbys.values():
                if sb["up"] and sb["replayed_lsn"] >= min_lsn:
                    return ("standby", sb["rows"]["profile:u1"][1])
            return ("primary", cluster.primary_rows["profile:u1"][1])

        self.assertEqual(read_heuristic_sticky(), "avatar-old")
        self.assertEqual(read_lsn_tracked(commit_lsn), ("primary", "avatar-new"))
        cluster.replay_on_standby("s1", commit_lsn)
        self.assertEqual(read_lsn_tracked(commit_lsn), ("standby", "avatar-new"))

    def test_monotonic_reads_time_travel_vs_session_pinning_and_lsn_failover(self):
        cluster = SimulatedPostgresCluster(standbys=("s1", "s2"), mode="async")
        w1 = cluster.write("feed", ["post-1"])
        w2 = cluster.write("feed", ["post-1", "post-2"])
        w3 = cluster.write("feed", ["post-1", "post-2", "post-3"])
        cluster.replay_on_standby("s1", w2["lsn"])
        cluster.replay_on_standby("s2", w1["lsn"])

        rr_views = [len(cluster.standbys[name]["rows"]["feed"][1]) for name in ("s1", "s2")]
        self.assertEqual(rr_views, [2, 1])

        session = {"id": "sess-42", "last_seen_lsn": 0}
        replica_order = ["s1", "s2"]

        def read_monotonic():
            preferred = replica_order[stable_hash64(session["id"]) % len(replica_order)]
            candidates = [preferred, *[r for r in replica_order if r != preferred]]
            for name in candidates:
                sb = cluster.standbys[name]
                if sb["up"] and sb["replayed_lsn"] >= session["last_seen_lsn"]:
                    session["last_seen_lsn"] = max(session["last_seen_lsn"], sb["replayed_lsn"])
                    return ("standby:" + name, list(sb["rows"]["feed"][1]))
            session["last_seen_lsn"] = max(session["last_seen_lsn"], cluster.primary_lsn)
            return ("primary", list(cluster.primary_rows["feed"][1]))

        session["id"] = next(f"s-{i}" for i in range(50) if replica_order[stable_hash64(f"s-{i}") % 2] == "s1")
        first_src, first_feed = read_monotonic()
        self.assertEqual((first_src, len(first_feed), session["last_seen_lsn"]), ("standby:s1", 2, 120))

        cluster.standbys["s1"]["up"] = False
        second_src, second_feed = read_monotonic()
        self.assertEqual((second_src, len(second_feed), session["last_seen_lsn"]), ("primary", 3, w3["lsn"]))

        cluster.replay_on_standby("s2", w2["lsn"])
        third_src, third_feed = read_monotonic()
        self.assertEqual((third_src, len(third_feed)), ("primary", 3))

    def test_async_failover_unreplicated_loss_and_sequence_id_recycling_collision(self):
        flawed = SimulatedPostgresCluster(standbys=("s1",), mode="async")
        ext_cache, ext_provider = {}, {}
        w_alice = flawed.write("order:alice", {"tenant": "tenant-A", "amount": 9900})
        self.assertEqual(w_alice["id"], "1001")
        ext_cache[f"order:{w_alice['id']}"] = {"tenant": "tenant-A", "pii": "alice@tenant-a.test"}
        ext_provider[w_alice["id"]] = "charged:tenant-A"

        flawed.now_ms = 30_000
        self.assertEqual(flawed.promote_standby(), "s1")
        self.assertNotIn("order:alice", flawed.standbys["s1"]["rows"])
        w_bob_bad = flawed.write("order:bob", {"tenant": "tenant-B", "amount": 1500})
        self.assertEqual(w_bob_bad["id"], "1001")
        self.assertEqual(ext_cache[f"order:{w_bob_bad['id']}"]["tenant"], "tenant-A")
        self.assertEqual(ext_provider[w_bob_bad["id"]], "charged:tenant-A")

        fixed = SimulatedPostgresCluster(standbys=("s1", "s2"), mode="semi_sync_quorum", quorum_k=1, commit_level="on")
        fixed_cache = {}
        w_a = fixed.write("order:alice", {"tenant": "tenant-A"}, use_uuid_id="00000000-0001-7000-8000-000000000001")
        fixed_cache[f"order:{w_a['id']}"] = {"tenant": "tenant-A"}
        self.assertEqual((fixed.standbys["s1"]["flushed_lsn"], fixed.standbys["s2"]["flushed_lsn"]), (110, 100))
        fixed.now_ms = 30_000
        promoted = fixed.promote_standby()
        self.assertEqual(promoted, "s1")
        self.assertIn("order:alice", fixed.standbys["s1"]["rows"])
        w_b = fixed.write("order:bob", {"tenant": "tenant-B"}, use_uuid_id="00000000-0002-7000-8000-000000000002")
        self.assertEqual(w_b["leader"], "s1")
        self.assertNotEqual(w_a["id"], w_b["id"])
        self.assertNotIn(f"order:{w_b['id']}", fixed_cache)

    def test_split_brain_partition_consensus_lease_watchdog_and_pooled_connection_fencing(self):
        unfenced = SimulatedPostgresCluster(standbys=("s1",), mode="async")
        unfenced.dcs_reachable_from_primary = False
        unfenced.now_ms = 31_000
        self.assertEqual(unfenced.promote_standby(enforce_lease=False), "s1")
        split_old = unfenced.write("acct:1", "spent-on-old-primary", enforce_fence=False, target="primary")
        split_new = unfenced.write("acct:1", "spent-on-new-primary", enforce_fence=False, target="active")
        self.assertTrue(split_old["committed"] and split_new["committed"])
        self.assertNotEqual(unfenced.primary_rows["acct:1"][1], unfenced.standbys["s1"]["rows"]["acct:1"][1])

        fenced = SimulatedPostgresCluster(standbys=("s1",), mode="async")
        fenced.dcs_reachable_from_primary = False
        fenced.now_ms = 26_000
        with self.assertRaises(RuntimeError):
            fenced.promote_standby(enforce_lease=True)

        fenced.now_ms = 27_000
        fenced.dcs_reachable_from_primary = True
        with self.assertRaises(RuntimeError):
            fenced.write("acct:1", "blocked-even-after-late-heal", enforce_fence=True, target="primary")
        self.assertTrue(fenced.primary_fenced)
        self.assertEqual(fenced.open_write_conns, 0)

        fenced.now_ms = 30_000
        self.assertEqual(fenced.promote_standby(enforce_lease=True), "s1")
        ok_new = fenced.write("acct:1", "clean-on-s1", enforce_fence=True, target="active")
        self.assertEqual((ok_new["committed"], ok_new["leader"]), (True, "s1"))
        with self.assertRaises(RuntimeError):
            fenced.write("acct:1", "stale-conn-to-old-primary", enforce_fence=True, target="primary")

    def test_scaling_ladder_read_replicas_replay_100_percent_write_wal_and_functional_split(self):
        primary_write_cap = 10_000
        core_crud_writes = 3_500
        audit_event_writes = 8_500
        total_writes = core_crud_writes + audit_event_writes

        for num_replicas in (0, 1, 5):
            wal_replayed_per_node = [total_writes] * (1 + num_replicas)
            self.assertTrue(all(w > primary_write_cap for w in wal_replayed_per_node))

        vertical_cap = 25_000
        self.assertLess(total_writes, vertical_cap)
        self.assertLess(core_crud_writes, primary_write_cap)
        self.assertLess(audit_event_writes, primary_write_cap)

    def test_shard_key_selection_range_hotspot_entity_hash_vs_tenant_colocation_and_celebrity_isolation(self):
        num_shards = 4
        recent_timestamps = list(range(4_000, 5_000))
        range_loads = [0] * num_shards
        for ts in recent_timestamps:
            range_loads[min(num_shards - 1, ts // 1_250)] += 1
        self.assertEqual(range_loads, [0, 0, 0, 1000])

        user_shards = {stable_hash64(f"user:{u}") % num_shards for u in range(20)}
        self.assertEqual(len(user_shards), num_shards)
        org_shards = {stable_hash64("org:acme") % num_shards for _ in range(20)}
        self.assertEqual(len(org_shards), 1)

        with closing(connect(":memory:")) as shard_a, closing(connect(":memory:")) as shard_dedicated:
            for db in (shard_a, shard_dedicated):
                db.execute("CREATE TABLE orgs(org_id TEXT PRIMARY KEY, name TEXT)")
                db.execute("CREATE TABLE memberships(org_id TEXT, user_id TEXT, PRIMARY KEY(org_id, user_id))")
            directory = {"org:small-1": shard_a, "org:small-2": shard_a, "org:whale": shard_dedicated}
            for org_id, db in directory.items():
                db.execute("INSERT INTO orgs VALUES(?, ?)", (org_id, org_id.upper()))
                db.execute("INSERT INTO memberships VALUES(?, 'u1')", (org_id,))
            joined = directory["org:small-1"].execute(
                "SELECT o.name, m.user_id FROM orgs o JOIN memberships m ON o.org_id=m.org_id WHERE o.org_id='org:small-1'"
            ).fetchall()
            self.assertEqual(joined, [("ORG:SMALL-1", "u1")])

    def test_cross_shard_secondary_lookup_scatter_gather_tail_and_outage_vs_global_directory(self):
        m_shards = 16
        per_shard_p99_slow_prob = 0.02
        scatter_slow_prob = 1.0 - ((1.0 - per_shard_p99_slow_prob) ** m_shards)
        self.assertGreater(scatter_slow_prob, 0.27)

        shards = [connect(":memory:") for _ in range(4)]
        directory = connect(":memory:")
        try:
            for s in shards:
                s.execute("CREATE TABLE users(org_id TEXT, email TEXT UNIQUE, user_id TEXT)")
            directory.execute("CREATE TABLE email_directory(email TEXT PRIMARY KEY, org_id TEXT, shard_id INTEGER)")

            shards[0].execute("INSERT INTO users VALUES('org:0', 'dup@acme.test', 'u-0')")
            shards[3].execute("INSERT INTO users VALUES('org:3', 'dup@acme.test', 'u-3')")
            dup_count = sum(
                s.execute("SELECT COUNT(*) FROM users WHERE email='dup@acme.test'").fetchone()[0] for s in shards
            )
            self.assertEqual(dup_count, 2)

            token = "tok_0003_9f8a7b"
            parsed_shard = int(token.split("_")[1])
            self.assertEqual(parsed_shard, 3)

            directory.execute("INSERT INTO email_directory VALUES('unique@acme.test', 'org:1', 1)")
            shards[1].execute("INSERT INTO users VALUES('org:1', 'unique@acme.test', 'u-clean')")
            with self.assertRaises(IntegrityError):
                directory.execute("INSERT INTO email_directory VALUES('unique@acme.test', 'org:3', 3)")

            shard_online = {0: True, 1: True, 2: False, 3: True}
            self.assertFalse(all(shard_online.values()))
            target_shard = directory.execute(
                "SELECT shard_id FROM email_directory WHERE email='unique@acme.test'"
            ).fetchone()[0]
            self.assertTrue(shard_online[target_shard])
            user_row = shards[target_shard].execute(
                "SELECT user_id FROM users WHERE email='unique@acme.test'"
            ).fetchone()
            self.assertEqual(user_row, ("u-clean",))
        finally:
            directory.close()
            for s in shards:
                s.close()

    def test_rebalancing_math_modulo_80_percent_vs_consistent_hashing_vnodes_vs_fixed_logical_shards(self):
        empty_ring = ConsistentHashRing([], vnodes=10)
        with self.assertRaises(ValueError):
            empty_ring.owner("k")

        keys = [f"tenant:{i}" for i in range(20_000)]

        exact_cycle_moved = sum((h % 4) != (h % 5) for h in range(20)) / 20.0
        self.assertEqual(exact_cycle_moved, 0.80)
        mod_moved = sum((stable_hash64(k) % 4) != (stable_hash64(k) % 5) for k in keys) / len(keys)
        mod_shuffled_between_old = sum(
            (stable_hash64(k) % 4) != (stable_hash64(k) % 5) and (stable_hash64(k) % 5) != 4 for k in keys
        )
        self.assertAlmostEqual(mod_moved, 0.80, delta=0.015)
        self.assertGreater(mod_shuffled_between_old, 10_000)

        nodes_4 = [f"cache-{i}" for i in range(4)]
        nodes_5 = [*nodes_4, "cache-4"]

        ring_1_before = ConsistentHashRing(nodes_4, vnodes=1)
        owners_1_before = [ring_1_before.owner(k) for k in keys]
        ring_1_after = ConsistentHashRing(nodes_5, vnodes=1)
        ring_1_after.add_node("cache-4")
        owners_1_after = [ring_1_after.owner(k) for k in keys]
        self.assertTrue(all(b == "cache-4" for a, b in zip(owners_1_before, owners_1_after) if a != b))
        skew_1 = max(owners_1_after.count(n) for n in nodes_5) / (len(keys) / 5.0)
        self.assertGreater(skew_1, 1.4)

        ring_v_before = ConsistentHashRing(nodes_4, vnodes=200)
        owners_v_before = [ring_v_before.owner(k) for k in keys]
        ring_v_after = ConsistentHashRing(nodes_5, vnodes=200)
        owners_v_after = [ring_v_after.owner(k) for k in keys]
        moved_v = sum(a != b for a, b in zip(owners_v_before, owners_v_after)) / len(keys)
        skew_v = max(owners_v_after.count(n) for n in nodes_5) / (len(keys) / 5.0)

        self.assertAlmostEqual(moved_v, 0.20, delta=0.025)
        self.assertTrue(all(b == "cache-4" for a, b in zip(owners_v_before, owners_v_after) if a != b))
        self.assertLess(skew_v, 1.18)
        self.assertLess(skew_v, skew_1)

        num_logical = 1024
        dir_4 = {s: f"db-{s % 4}" for s in range(num_logical)}
        moved_per_db = {f"db-{i}": 0 for i in range(4)}
        dir_5 = {}
        for s, old_db in dir_4.items():
            if moved_per_db[old_db] < 51:
                dir_5[s] = "db-4"
                moved_per_db[old_db] += 1
            else:
                dir_5[s] = old_db

        logical_moved_key_ratio = sum(
            dir_4[stable_hash64(k) % num_logical] != dir_5[stable_hash64(k) % num_logical] for k in keys
        ) / len(keys)
        self.assertAlmostEqual(logical_moved_key_ratio, 204 / 1024, delta=0.015)

        physical_dbs = {f"db-{i}": {} for i in range(5)}
        fenced_host_shards = set()

        def route_logical_write(client_dir, key: str, val: str):
            lshard = stable_hash64(key) % num_logical
            host = client_dir[lshard]
            if (host, lshard) in fenced_host_shards:
                raise RuntimeError(f"MIGRATED_SHARD_FENCED: ({host}, {lshard}) moved; refresh directory")
            physical_dbs[host][(lshard, key)] = val
            return host, lshard

        migrated_key = next(k for k in keys if (stable_hash64(k) % num_logical) == 0)
        self.assertEqual(route_logical_write(dir_4, migrated_key, "stale-on-db0"), ("db-0", 0))
        self.assertEqual(route_logical_write(dir_5, migrated_key, "fresh-on-db4"), ("db-4", 0))
        self.assertNotEqual(physical_dbs["db-0"][(0, migrated_key)], physical_dbs["db-4"][(0, migrated_key)])

        fenced_host_shards.add(("db-0", 0))
        with self.assertRaises(RuntimeError):
            route_logical_write(dir_4, migrated_key, "blocked-stale-write")
        self.assertEqual(route_logical_write(dir_5, migrated_key, "authoritative-on-db4"), ("db-4", 0))
        self.assertEqual(physical_dbs["db-4"][(0, migrated_key)], "authoritative-on-db4")

    def test_saturated_db_live_migration_wal_exhaustion_vs_five_strategies(self):
        def simulate_logical_catchup(initial_backlog, inflow_per_s, replay_per_s, max_slot_wal, seconds=120):
            backlog = initial_backlog
            for t in range(1, seconds + 1):
                backlog = max(0, backlog + inflow_per_s - replay_per_s)
                if backlog > max_slot_wal:
                    return {"converged": False, "slot_invalidated": True, "at_s": t, "backlog": backlog}
                if backlog == 0:
                    return {"converged": True, "slot_invalidated": False, "at_s": t, "backlog": 0}
            return {"converged": backlog == 0, "slot_invalidated": False, "at_s": seconds, "backlog": backlog}

        flawed_gt = simulate_logical_catchup(initial_backlog=50_000, inflow_per_s=10_000, replay_per_s=8_000, max_slot_wal=100_000)
        self.assertFalse(flawed_gt["converged"])
        self.assertTrue(flawed_gt["slot_invalidated"])

        flawed_eq = simulate_logical_catchup(initial_backlog=50_000, inflow_per_s=8_000, replay_per_s=8_000, max_slot_wal=100_000)
        self.assertFalse(flawed_eq["converged"])
        self.assertEqual(flawed_eq["backlog"], 50_000)

        source_rows = {f"org:{i}": f"v1-{i}" for i in range(100)}
        split_left, split_right = dict(source_rows), dict(source_rows)
        fenced = {"old-primary"}

        def write_row(host, rows, key, value):
            if host in fenced:
                raise RuntimeError(f"FENCED: {host} rejects writes; refresh routing")
            rows[key] = value

        routing = {k: ("left" if int(k.split(":")[1]) < 50 else "right") for k in source_rows}
        with self.assertRaises(RuntimeError):
            write_row("old-primary", source_rows, "org:75", "stale-75")
        self.assertEqual(source_rows["org:75"], "v1-75")
        write_row(routing["org:75"], split_right, "org:75", "v2-75")
        self.assertEqual(split_right["org:75"], "v2-75")
        read_routed = lambda k: (split_left if routing[k] == "left" else split_right)[k]
        self.assertEqual((read_routed("org:10"), read_routed("org:75")), ("v1-10", "v2-75"))
        for k in list(split_left):
            if routing[k] != "left":
                del split_left[k]
        for k in list(split_right):
            if routing[k] != "right":
                del split_right[k]
        self.assertEqual(len(split_left) + len(split_right), 100)
        self.assertTrue(set(split_left).isdisjoint(split_right))
        self.assertEqual(read_routed("org:75"), "v2-75")

        slice_res = simulate_logical_catchup(initial_backlog=20_000, inflow_per_s=500, replay_per_s=8_000, max_slot_wal=100_000)
        self.assertTrue(slice_res["converged"])

        overprov = simulate_logical_catchup(initial_backlog=50_000, inflow_per_s=10_000, replay_per_s=25_000, max_slot_wal=100_000)
        self.assertTrue(overprov["converged"])

        maint = simulate_logical_catchup(initial_backlog=50_000, inflow_per_s=0, replay_per_s=8_000, max_slot_wal=100_000)
        self.assertTrue(maint["converged"])
        self.assertLessEqual(maint["at_s"], 7)

        tenant_dir = {f"org:old-{i}": "shard-old" for i in range(10)}
        shards_data = {"shard-old": {k: "existing" for k in tenant_dir}, "shard-new": {}}
        for i in range(5):
            new_org = f"org:new-{i}"
            tenant_dir[new_org] = "shard-new"
            shards_data[tenant_dir[new_org]][new_org] = "created-live"
        self.assertTrue(set(shards_data["shard-old"]).isdisjoint(shards_data["shard-new"]))
        self.assertEqual(len(shards_data["shard-new"]), 5)
        self.assertEqual(len(shards_data["shard-old"]), 10)

    def test_cross_shard_tail_at_scale_and_offset_amplification_vs_cdc_read_model(self):
        self.assertAlmostEqual(1.0 - ((1.0 - 0.01) ** 64), 0.4744, delta=0.001)

        n_shards, rows_per_shard, offset, limit = 16, 200, 100, 20
        shards = [[] for _ in range(n_shards)]
        with closing(connect(":memory:")) as cdc_db:
            cdc_db.execute("CREATE TABLE global_events(created_ts INTEGER NOT NULL, id TEXT NOT NULL, shard_id INTEGER NOT NULL)")
            cdc_db.execute("CREATE INDEX idx_global_ts_id ON global_events(created_ts DESC, id DESC)")

            for s in range(n_shards):
                base_ts = 200_000 if s == 0 else 100_000 + s
                for j in range(rows_per_shard):
                    row = (base_ts + j * 100, f"s{s:02d}-r{j:03d}", s)
                    shards[s].append(row)
                    cdc_db.execute("INSERT INTO global_events VALUES(?, ?, ?)", row)
            for s in shards:
                s.sort(reverse=True)

            naive_merged = sorted([r for s in shards for r in s[:limit]], reverse=True)
            naive_page = naive_merged[offset : offset + limit]

            scatter_scanned = 0
            scatter_merged = []
            for s in shards:
                chunk = s[: offset + limit]
                scatter_scanned += len(chunk)
                scatter_merged.extend(chunk)
            scatter_merged.sort(reverse=True)
            scatter_page = scatter_merged[offset : offset + limit]

            anchor_ts, anchor_id = cdc_db.execute(
                "SELECT created_ts, id FROM global_events ORDER BY created_ts DESC, id DESC LIMIT 1 OFFSET ?",
                (offset - 1,),
            ).fetchone()
            plan = " ".join(
                str(r) for r in cdc_db.execute(
                    "EXPLAIN QUERY PLAN SELECT created_ts, id, shard_id FROM global_events "
                    "WHERE (created_ts < ?) OR (created_ts = ? AND id < ?) "
                    "ORDER BY created_ts DESC, id DESC LIMIT ?",
                    (anchor_ts, anchor_ts, anchor_id, limit + 1),
                ).fetchall()
            )
            cdc_fetched = cdc_db.execute(
                "SELECT created_ts, id, shard_id FROM global_events "
                "WHERE (created_ts < ?) OR (created_ts = ? AND id < ?) "
                "ORDER BY created_ts DESC, id DESC LIMIT ?",
                (anchor_ts, anchor_ts, anchor_id, limit + 1),
            ).fetchall()
            cdc_page = cdc_fetched[:limit]

            self.assertNotEqual(naive_page, scatter_page)
            self.assertEqual(scatter_page, cdc_page)
            self.assertEqual(scatter_scanned, n_shards * (offset + limit))
            self.assertEqual(len(cdc_fetched), limit + 1)
            self.assertIn("idx_global_ts_id", plan)

    def test_oltp_row_store_vs_olap_column_store_single_row_parts_and_column_pruning(self):
        cols = [f"c{i}" for i in range(20)]

        class RowStore:
            def __init__(self):
                self.rows = []
                self.fields_read = 0

            def insert_rows(self, batch):
                self.rows.extend(batch)

            def sum_columns(self, target_cols):
                totals = {c: 0 for c in target_cols}
                for row in self.rows:
                    self.fields_read += len(row)
                    for c in target_cols:
                        totals[c] += row[c]
                return totals

        class ColumnStore:
            def __init__(self, max_parts=300):
                self.max_parts = max_parts
                self.parts = []
                self.fields_read = 0

            def insert_batch(self, batch):
                if len(self.parts) >= self.max_parts:
                    raise RuntimeError("Too many parts: batch inserts via Kafka/buffer instead of 1-row inserts")
                part = {c: [r[c] for r in batch] for c in cols}
                self.parts.append(part)

            def sum_columns(self, target_cols):
                totals = {c: 0 for c in target_cols}
                for part in self.parts:
                    for c in target_cols:
                        values = part[c]
                        self.fields_read += len(values)
                        totals[c] += sum(values)
                return totals

        sample_rows = [{c: (idx % 7) + 1 for c in cols} for idx in range(500)]

        bad_olap = ColumnStore(max_parts=300)
        with self.assertRaisesRegex(RuntimeError, "Too many parts"):
            for row in sample_rows:
                bad_olap.insert_batch([row])

        row_store = RowStore()
        row_store.insert_rows(sample_rows)
        good_olap = ColumnStore(max_parts=300)
        for i in range(0, len(sample_rows), 100):
            good_olap.insert_batch(sample_rows[i : i + 100])
        self.assertEqual(len(good_olap.parts), 5)

        row_sum = row_store.sum_columns(["c0", "c1"])
        col_sum = good_olap.sum_columns(["c0", "c1"])
        self.assertEqual(row_sum, col_sum)
        self.assertEqual(row_store.fields_read, 500 * 20)
        self.assertEqual(good_olap.fields_read, 500 * 2)

        with closing(connect(":memory:")) as oltp:
            oltp.execute("CREATE TABLE accounts(id TEXT PRIMARY KEY, email TEXT UNIQUE, credits INTEGER)")
            oltp.execute("INSERT INTO accounts VALUES('a1', 'u@acme.test', 100)")
            oltp.execute("UPDATE accounts SET credits = credits - 25 WHERE id = 'a1'")
            self.assertEqual(oltp.execute("SELECT credits FROM accounts WHERE id='a1'").fetchone()[0], 75)
            with self.assertRaises(IntegrityError):
                oltp.execute("INSERT INTO accounts VALUES('a2', 'u@acme.test', 50)")

    def test_cross_shard_transfer_silent_zero_row_update_and_coordinator_pending_ledger(self):
        with closing(connect(":memory:")) as shard_a, closing(connect(":memory:")) as shard_b, closing(connect(":memory:")) as coord:
            for s in (shard_a, shard_b):
                s.execute("CREATE TABLE accounts(id TEXT PRIMARY KEY, credits INTEGER NOT NULL CHECK(credits >= 0))")
                s.execute(
                    "CREATE TABLE pending_holds(transfer_id TEXT PRIMARY KEY, account_id TEXT, amount INTEGER, status TEXT)"
                )
                s.execute("CREATE TABLE applied_credits(transfer_id TEXT PRIMARY KEY, account_id TEXT, amount INTEGER)")
            coord.execute("CREATE TABLE transfers(transfer_id TEXT PRIMARY KEY, status TEXT NOT NULL)")

            shard_a.execute("INSERT INTO accounts VALUES('acct-a', 100)")
            shard_b.execute("INSERT INTO accounts VALUES('acct-b', 0)")

            cur = shard_a.execute("UPDATE accounts SET credits = credits - 150 WHERE id = 'acct-a' AND credits >= 150")
            self.assertEqual(cur.rowcount, 0)
            flawed_total = shard_a.execute("SELECT credits FROM accounts WHERE id='acct-a'").fetchone()[0] + 150
            self.assertEqual(flawed_total, 250)
            self.assertEqual(shard_a.execute("SELECT credits FROM accounts WHERE id='acct-a'").fetchone()[0], 100)

            def reserve_source(tid: str, amount: int) -> bool:
                c = shard_a.execute(
                    "UPDATE accounts SET credits = credits - ? WHERE id = 'acct-a' AND credits >= ?",
                    (amount, amount),
                )
                if c.rowcount != 1:
                    return False
                shard_a.execute("INSERT INTO pending_holds VALUES(?, 'acct-a', ?, 'pending')", (tid, amount))
                return True

            def commit_at_coordinator(tid: str) -> bool:
                c = coord.execute(
                    "UPDATE transfers SET status = 'committed' WHERE transfer_id = ? AND status = 'pending'",
                    (tid,),
                )
                return c.rowcount == 1

            def release_source_hold(tid: str) -> str:
                rel = shard_a.execute(
                    "UPDATE pending_holds SET status = 'aborted' WHERE transfer_id = ? AND status = 'pending' RETURNING amount",
                    (tid,),
                ).fetchone()
                if rel is not None:
                    shard_a.execute("UPDATE accounts SET credits = credits + ? WHERE id = 'acct-a'", (rel[0],))
                    return "aborted_and_refunded"
                return "already_finalized"

            def abort_if_pending(tid: str, check_coord_cas: bool = True) -> str:
                c = coord.execute(
                    "UPDATE transfers SET status = 'aborted' WHERE transfer_id = ? AND status = 'pending'",
                    (tid,),
                )
                if check_coord_cas and c.rowcount != 1:
                    cur_status = coord.execute("SELECT status FROM transfers WHERE transfer_id = ?", (tid,)).fetchone()
                    if not cur_status or cur_status[0] != "aborted":
                        return "refused_already_committed"
                return release_source_hold(tid)

            def roll_forward_committed(tid: str, require_settled_hold: bool = True) -> str:
                row = coord.execute("SELECT status FROM transfers WHERE transfer_id = ?", (tid,)).fetchone()
                if not row or row[0] != "committed":
                    return "not_committed"
                settled = shard_a.execute(
                    "UPDATE pending_holds SET status = 'settled' WHERE transfer_id = ? AND status = 'pending' RETURNING amount",
                    (tid,),
                ).fetchone()
                if settled is not None:
                    amount = settled[0]
                else:
                    hold_row = shard_a.execute(
                        "SELECT status, amount FROM pending_holds WHERE transfer_id = ?",
                        (tid,),
                    ).fetchone()
                    if require_settled_hold and (not hold_row or hold_row[0] != "settled"):
                        raise RuntimeError(f"INVARIANT_BROKEN: committed transfer {tid} hold is {hold_row}")
                    amount = hold_row[1]
                ins = shard_b.execute(
                    "INSERT OR IGNORE INTO applied_credits VALUES(?, 'acct-b', ?)",
                    (tid, amount),
                )
                if ins.rowcount == 1:
                    shard_b.execute("UPDATE accounts SET credits = credits + ? WHERE id = 'acct-b'", (amount,))
                return "rolled_forward"

            coord.execute("INSERT INTO transfers VALUES('tx-1', 'pending')")
            self.assertTrue(reserve_source("tx-1", 40))
            self.assertEqual(abort_if_pending("tx-1"), "aborted_and_refunded")
            self.assertEqual(abort_if_pending("tx-1"), "already_finalized")
            self.assertFalse(commit_at_coordinator("tx-1"))
            self.assertEqual(shard_a.execute("SELECT credits FROM accounts WHERE id='acct-a'").fetchone()[0], 100)
            self.assertEqual(shard_b.execute("SELECT credits FROM accounts WHERE id='acct-b'").fetchone()[0], 0)

            coord.execute("INSERT INTO transfers VALUES('tx-2', 'pending')")
            self.assertTrue(reserve_source("tx-2", 40))
            pre_commit_snapshot = coord.execute("SELECT status FROM transfers WHERE transfer_id='tx-2'").fetchone()[0]
            self.assertEqual(pre_commit_snapshot, "pending")
            self.assertTrue(commit_at_coordinator("tx-2"))
            self.assertEqual(abort_if_pending("tx-2", check_coord_cas=True), "refused_already_committed")
            for _ in range(3):
                self.assertEqual(roll_forward_committed("tx-2", require_settled_hold=True), "rolled_forward")
            self.assertEqual(release_source_hold("tx-2"), "already_finalized")
            bal_a = shard_a.execute("SELECT credits FROM accounts WHERE id='acct-a'").fetchone()[0]
            bal_b = shard_b.execute("SELECT credits FROM accounts WHERE id='acct-b'").fetchone()[0]
            self.assertEqual((bal_a, bal_b, bal_a + bal_b), (60, 40, 100))

            coord.execute("INSERT INTO transfers VALUES('tx-flawed', 'pending')")
            self.assertTrue(reserve_source("tx-flawed", 20))
            self.assertTrue(commit_at_coordinator("tx-flawed"))
            self.assertEqual(abort_if_pending("tx-flawed", check_coord_cas=False), "aborted_and_refunded")
            with self.assertRaises(RuntimeError):
                roll_forward_committed("tx-flawed", require_settled_hold=True)
            self.assertEqual(roll_forward_committed("tx-flawed", require_settled_hold=False), "rolled_forward")
            m_a = shard_a.execute("SELECT credits FROM accounts WHERE id='acct-a'").fetchone()[0]
            m_b = shard_b.execute("SELECT credits FROM accounts WHERE id='acct-b'").fetchone()[0]
            self.assertEqual((m_a, m_b, m_a + m_b), (60, 60, 120))

    def test_multi_region_active_active_pacelc_vs_append_only_logs_and_geo_pinned_cells(self):
        us_cell = {"seats_remaining": 1, "emails": set(), "audit_events": set()}
        eu_cell = {"seats_remaining": 1, "emails": set(), "audit_events": set()}
        us_granted = us_cell["seats_remaining"] > 0
        eu_granted = eu_cell["seats_remaining"] > 0
        if us_granted:
            us_cell["seats_remaining"] -= 1
            us_cell["emails"].add(("org:global", "alice@acme.test", "us-user"))
        if eu_granted:
            eu_cell["seats_remaining"] -= 1
            eu_cell["emails"].add(("org:global", "alice@acme.test", "eu-user"))
        self.assertEqual((us_granted, eu_granted), (True, True))
        merged_emails = us_cell["emails"] | eu_cell["emails"]
        self.assertEqual(len([e for e in merged_emails if e[1] == "alice@acme.test"]), 2)

        us_cell["audit_events"].add(("event-0001", "login", "us"))
        eu_cell["audit_events"].add(("event-0002", "login", "eu"))
        self.assertEqual(len(us_cell["audit_events"] | eu_cell["audit_events"]), 2)

        region_dir = {"org:us-co": "us-east", "org:eu-co": "eu-west", "org:eu-co-2": "eu-west"}
        cells = {
            "us-east": {"up": True, "seats": {"org:us-co": 1}, "emails": set()},
            "eu-west": {"up": True, "seats": {"org:eu-co": 1, "org:eu-co-2": 1}, "emails": set()},
        }

        def claim_seat_geo_pinned(caller_region: str, org_id: str, email: str):
            home = region_dir[org_id]
            cell = cells[home]
            rtt_ms = 5 if caller_region == home else 85
            if not cell["up"]:
                return ("region_down", home, rtt_ms)
            if cell["seats"][org_id] <= 0 or (org_id, email) in cell["emails"]:
                return ("rejected", home, rtt_ms)
            cell["seats"][org_id] -= 1
            cell["emails"].add((org_id, email))
            return ("granted", home, rtt_ms)

        self.assertEqual(claim_seat_geo_pinned("eu-west", "org:eu-co", "eva@eu.test"), ("granted", "eu-west", 5))
        self.assertEqual(claim_seat_geo_pinned("us-east", "org:eu-co", "traveler@eu.test"), ("rejected", "eu-west", 85))
        self.assertEqual(claim_seat_geo_pinned("eu-west", "org:eu-co", "eva@eu.test"), ("rejected", "eu-west", 5))
        self.assertEqual(cells["us-east"]["emails"], set())
        cells["us-east"]["up"] = False
        self.assertEqual(claim_seat_geo_pinned("us-east", "org:us-co", "bob@us.test"), ("region_down", "us-east", 5))
        self.assertEqual(claim_seat_geo_pinned("eu-west", "org:eu-co-2", "anna@eu2.test"), ("granted", "eu-west", 5))


if __name__ == "__main__":
    unittest.main()
