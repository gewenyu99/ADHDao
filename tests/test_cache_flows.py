import asyncio
from collections import OrderedDict
from copy import deepcopy
import gc
from pathlib import Path
import random
import re
import unittest


class CrossSlotError(Exception):
    pass


class OutOfMemoryError(Exception):
    pass


def crc16_xmodem(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def redis_hash_slot(key: str) -> int:
    s = key.find("{")
    if s != -1:
        e = key.find("}", s + 1)
        if e != -1 and e != s + 1:
            key = key[s + 1 : e]
    return crc16_xmodem(key.encode("utf-8")) % 16384


class SimulatedRedis:
    def __init__(self, max_keys=None, policy="noeviction", cluster=True):
        self.now_ms = 0
        self.max_keys = max_keys
        self.policy = policy
        self.cluster = cluster
        self.data = OrderedDict()
        self.freq = {}
        self.evicted_keys = 0
        self.evicted_names = []

    def advance(self, ms: int):
        self.now_ms += ms

    def _purge_expired(self, key=None):
        if key is not None:
            entry = self.data.get(key)
            if entry is not None and entry[1] is not None and self.now_ms >= entry[1]:
                del self.data[key]
                self.freq.pop(key, None)
            return
        expired = [k for k, (_, exp) in self.data.items() if exp is not None and self.now_ms >= exp]
        for k in expired:
            del self.data[k]
            self.freq.pop(k, None)

    def _check_slots(self, *keys):
        if not self.cluster or len(keys) <= 1:
            return
        slots = {redis_hash_slot(k) for k in keys}
        if len(slots) > 1:
            raise CrossSlotError("CROSSSLOT Keys in request don't hash to the same slot")

    def _enforce_memory(self, incoming_key):
        self._purge_expired()
        if self.max_keys is None or incoming_key in self.data or len(self.data) < self.max_keys:
            return
        if self.policy == "noeviction" or not self.data:
            raise OutOfMemoryError("OOM command not allowed when used memory > 'maxmemory'")
        if self.policy == "allkeys-lru":
            victim, _ = self.data.popitem(last=False)
            self.freq.pop(victim, None)
            self.evicted_keys += 1
            self.evicted_names.append(victim)
            return
        if self.policy == "allkeys-lfu":
            victim = min(self.data.keys(), key=lambda k: self.freq.get(k, 1))
            del self.data[victim]
            self.freq.pop(victim, None)
            self.evicted_keys += 1
            self.evicted_names.append(victim)
            return
        if self.policy == "volatile-lru":
            for k, (_, exp) in list(self.data.items()):
                if exp is not None:
                    del self.data[k]
                    self.freq.pop(k, None)
                    self.evicted_keys += 1
                    self.evicted_names.append(k)
                    return
            raise OutOfMemoryError("OOM no volatile keys to evict")
        raise ValueError(f"Unsupported policy {self.policy}")

    def get(self, key, sliding_ttl_ms=None):
        self._purge_expired(key)
        entry = self.data.get(key)
        if entry is None:
            return None
        val, exp = entry
        if sliding_ttl_ms is not None and exp is not None:
            self.data[key] = (val, self.now_ms + int(sliding_ttl_ms))
        self.data.move_to_end(key)
        self.freq[key] = self.freq.get(key, 0) + 1
        return val

    def set(self, key, value, nx=False, px=None):
        self._purge_expired(key)
        if px is not None:
            px = int(px)
            if px <= 0:
                raise ValueError("ERR invalid expire time in 'set' command")
        if nx and key in self.data:
            return False
        self._enforce_memory(key)
        exp = None if px is None else self.now_ms + px
        self.data[key] = (value, exp)
        self.data.move_to_end(key)
        self.freq[key] = 1
        return True

    def flushall(self):
        self.data.clear()
        self.freq.clear()

    def delete(self, *keys):
        self._check_slots(*keys)
        removed = 0
        for k in keys:
            self._purge_expired(k)
            if k in self.data:
                del self.data[k]
                self.freq.pop(k, None)
                removed += 1
        return removed

    def eval_fenced_fill(self, value_key, lease_key, token, encoded_value, value_ttl_ms):
        self._check_slots(value_key, lease_key)
        if not isinstance(value_ttl_ms, int) or isinstance(value_ttl_ms, bool) or value_ttl_ms < 1:
            raise ValueError("ERR invalid ttl")
        if not isinstance(token, str):
            return 0
        stored = self.get(lease_key)
        if stored is not None and stored == token:
            self.set(value_key, encoded_value, px=value_ttl_ms)
            self.delete(lease_key)
            return 1
        return 0

    def eval_fenced_release(self, lease_key, token):
        if not isinstance(token, str):
            return 0
        stored = self.get(lease_key)
        if stored is not None and stored == token:
            return self.delete(lease_key)
        return 0


class Singleflight:
    def __init__(self, isolate_values=True, detach_cancel=True, fetch_timeout=1.0, cancel_when_empty=False):
        self.in_flight = {}
        self.isolate_values = isolate_values
        self.detach_cancel = detach_cancel
        self.fetch_timeout = fetch_timeout
        self.cancel_when_empty = cancel_when_empty

    async def do(self, key, fn):
        if key not in self.in_flight:
            async def runner():
                try:
                    return await asyncio.wait_for(fn(), timeout=self.fetch_timeout)
                finally:
                    current = self.in_flight.get(key)
                    if current is not None and current[0] is task:
                        self.in_flight.pop(key, None)

            task = asyncio.create_task(runner())

            def _swallow_orphan_exception(done):
                if not done.cancelled():
                    done.exception()

            task.add_done_callback(_swallow_orphan_exception)
            self.in_flight[key] = [task, 0]

        entry = self.in_flight[key]
        shared = entry[0]
        entry[1] += 1
        try:
            if self.detach_cancel:
                result = await asyncio.shield(shared)
            else:
                try:
                    result = await shared
                except asyncio.CancelledError:
                    self.in_flight.pop(key, None)
                    shared.cancel()
                    raise
        except asyncio.CancelledError:
            entry[1] -= 1
            if self.cancel_when_empty and entry[1] == 0:
                self.in_flight.pop(key, None)
                shared.cancel()
            raise
        else:
            entry[1] -= 1
            return deepcopy(result) if self.isolate_values else result


class CacheFlowsTest(unittest.TestCase):
    def test_lua_script_present_in_playbook_and_input_validation(self):
        refs = Path(__file__).resolve().parents[1] / "skills/adhdao/references"
        playbook = (refs / "shared-state-playbook.md").read_text(encoding="utf-8")
        guide = (refs / "shared-state-guide.md").read_text(encoding="utf-8")
        self.assertIn("(shared-state-playbook.md)", guide)
        blocks = re.findall(r"```lua\n(.*?)\n```", playbook, flags=re.S)
        self.assertEqual(len(blocks), 1, "Expected one canonical Lua fenced-fill script in shared-state-playbook.md")
        lua = blocks[0]
        for token in (
            "local ttl = tonumber(ARGV[3])",
            "if not ttl or ttl < 1 then",
            "redis.call('GET', KEYS[2]) == ARGV[1]",
            "redis.call('SET', KEYS[1], ARGV[2], 'PX', ttl)",
            "redis.call('DEL', KEYS[2])",
            "return 1",
            "return 0",
        ):
            self.assertIn(token, lua)

        redis = SimulatedRedis(cluster=True)
        self.assertEqual(redis.eval_fenced_fill("{a}", "{a}:lease", None, "poison", 5_000), 0)
        self.assertIsNone(redis.get("{a}"))
        with self.assertRaises(ValueError):
            redis.set("{a}", "v1", px=0)
        with self.assertRaises(ValueError):
            redis.eval_fenced_fill("{a}", "{a}:lease", "tok-1", "v1", 0)

    def test_redis_cluster_hash_tags_and_crossslot_rejection(self):
        self.assertEqual(crc16_xmodem(b"123456789"), 0x31C3)
        self.assertEqual(redis_hash_slot("123456789"), 0x31C3 % 16384)
        self.assertNotEqual(redis_hash_slot("org:123"), redis_hash_slot("org:123:lease"))
        self.assertNotEqual(redis_hash_slot("{}"), redis_hash_slot("{}:lease"))
        self.assertEqual(redis_hash_slot("org:{}:123"), crc16_xmodem(b"org:{}:123") % 16384)
        self.assertEqual(redis_hash_slot("{org}1}"), redis_hash_slot("{org}2}"))
        self.assertEqual(redis_hash_slot("{org:123}"), redis_hash_slot("{org:123}:lease"))

        self.assertEqual(redis_hash_slot("{org:global}#0"), redis_hash_slot("{org:global}#1"))
        self.assertNotEqual(redis_hash_slot("{org:global#0}"), redis_hash_slot("{org:global#1}"))
        self.assertEqual(redis_hash_slot("{org:global#0}"), redis_hash_slot("{org:global#0}:lease"))
        self.assertEqual(redis_hash_slot("{org:global#1}"), redis_hash_slot("{org:global#1}:lease"))

        redis = SimulatedRedis(cluster=True)
        with self.assertRaises(CrossSlotError):
            redis.delete("org:123", "org:123:lease")
        with self.assertRaises(CrossSlotError):
            redis.eval_fenced_fill("org:123", "org:123:lease", "tok-1", "v1", 60_000)

        self.assertTrue(redis.set("{org:123}:lease", "tok-1", nx=True, px=1000))
        self.assertEqual(redis.eval_fenced_fill("{org:123}", "{org:123}:lease", "tok-1", "v1", 60_000), 1)
        self.assertEqual(redis.get("{org:123}"), "v1")
        self.assertIsNone(redis.get("{org:123}:lease"))

    def test_singleflight_coalescing_cleanup_on_reject_and_sync_throw(self):
        async def run():
            poisoned_map = {}
            bad_calls = 0

            async def flawed_do(key, fn):
                nonlocal bad_calls
                if key not in poisoned_map:
                    bad_calls += 1
                    poisoned_map[key] = asyncio.create_task(fn())
                return await poisoned_map[key]

            async def fail_once():
                if bad_calls == 1:
                    raise RuntimeError("origin error")
                return {"ok": True}

            with self.assertRaises(RuntimeError):
                await flawed_do("k", fail_once)
            with self.assertRaises(RuntimeError):
                await flawed_do("k", fail_once)
            self.assertEqual(bad_calls, 1)

            sf = Singleflight()
            calls = 0

            def sync_explode():
                nonlocal calls
                calls += 1
                raise ValueError("sync failure before awaitable")

            with self.assertRaises(ValueError):
                await sf.do("k", sync_explode)
            self.assertEqual(sf.in_flight, {})

            gate = asyncio.Event()

            async def failing_then_passing():
                nonlocal calls
                calls += 1
                if calls == 2:
                    await gate.wait()
                    raise RuntimeError("origin error")
                return {"ok": True}

            t1 = asyncio.create_task(sf.do("k", failing_then_passing))
            t2 = asyncio.create_task(sf.do("k", failing_then_passing))
            await asyncio.sleep(0)
            gate.set()
            res = await asyncio.gather(t1, t2, return_exceptions=True)
            self.assertTrue(all(isinstance(r, RuntimeError) for r in res))
            self.assertEqual(calls, 2)
            self.assertEqual(sf.in_flight, {})

            fresh = await sf.do("k", failing_then_passing)
            self.assertEqual(fresh, {"ok": True})
            self.assertEqual(calls, 3)

        asyncio.run(run())

    def test_singleflight_initiator_abort_and_all_waiters_cancel_cleanup(self):
        async def run_initiator_cancel(detach_cancel):
            sf = Singleflight(detach_cancel=detach_cancel)
            started, release = asyncio.Event(), asyncio.Event()
            calls = 0

            async def slow_origin():
                nonlocal calls
                calls += 1
                started.set()
                await release.wait()
                return {"name": "acme"}

            caller1 = asyncio.create_task(sf.do("org:1", slow_origin))
            await started.wait()
            caller2 = asyncio.create_task(sf.do("org:1", slow_origin))
            await asyncio.sleep(0)

            caller1.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await caller1

            release.set()
            try:
                r2 = await caller2
            except asyncio.CancelledError:
                r2 = "cancelled"
            await asyncio.sleep(0)
            return r2, calls, sf.in_flight == {}

        self.assertEqual(asyncio.run(run_initiator_cancel(detach_cancel=False)), ("cancelled", 1, True))
        self.assertEqual(asyncio.run(run_initiator_cancel(detach_cancel=True)), ({"name": "acme"}, 1, True))

        async def run_all_cancel():
            loop = asyncio.get_running_loop()
            loop_errors = []
            loop.set_exception_handler(lambda _loop, ctx: loop_errors.append(ctx))

            sf_bg = Singleflight(detach_cancel=True, fetch_timeout=0.5, cancel_when_empty=False)
            started, release = asyncio.Event(), asyncio.Event()

            async def boom():
                started.set()
                await release.wait()
                raise RuntimeError("origin failed after caller left")

            t1 = asyncio.create_task(sf_bg.do("org:bg", boom))
            await started.wait()
            bg_task = sf_bg.in_flight["org:bg"][0]
            bg_done = asyncio.Event()
            bg_task.add_done_callback(lambda _: bg_done.set())
            t1.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await t1
            release.set()
            await bg_done.wait()
            del bg_task
            gc.collect()
            self.assertEqual(sf_bg.in_flight, {})

            sf_stop = Singleflight(detach_cancel=True, fetch_timeout=5.0, cancel_when_empty=True)
            started2, cancelled_flag = asyncio.Event(), False

            async def hung_origin():
                nonlocal cancelled_flag
                started2.set()
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    cancelled_flag = True
                    raise

            t2 = asyncio.create_task(sf_stop.do("org:hung", hung_origin))
            await started2.wait()
            hung_task = sf_stop.in_flight["org:hung"][0]
            hung_done = asyncio.Event()
            hung_task.add_done_callback(lambda _: hung_done.set())
            t2.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await t2
            await hung_done.wait()
            del hung_task
            gc.collect()
            return loop_errors, cancelled_flag, sf_stop.in_flight == {}

        errors, stopped, cleaned = asyncio.run(run_all_cancel())
        self.assertEqual(errors, [])
        self.assertTrue(stopped)
        self.assertTrue(cleaned)

    def test_singleflight_and_l1_shared_return_mutation_isolation(self):
        async def run(isolate):
            sf = Singleflight(isolate_values=isolate)
            gate = asyncio.Event()

            async def fetch():
                await gate.wait()
                return {"roles": ["viewer"], "meta": {"tier": "pro"}}

            t1 = asyncio.create_task(sf.do("org:1", fetch))
            t2 = asyncio.create_task(sf.do("org:1", fetch))
            await asyncio.sleep(0)
            gate.set()
            r1, r2 = await asyncio.gather(t1, t2)
            r1["roles"].append("admin")
            r1["meta"]["tier"] = "tampered"
            return r2

        self.assertEqual(asyncio.run(run(isolate=False))["roles"], ["viewer", "admin"])
        self.assertEqual(asyncio.run(run(isolate=True)), {"roles": ["viewer"], "meta": {"tier": "pro"}})

        l1 = {"org:1": {"roles": ["viewer"]}}
        flawed_hit = l1["org:1"]
        flawed_hit["roles"].append("admin")
        self.assertEqual(l1["org:1"]["roles"], ["viewer", "admin"])

        l1_clean = {"org:1": {"roles": ["viewer"]}}
        hit1 = deepcopy(l1_clean["org:1"])
        hit1["roles"].append("admin")
        self.assertEqual(deepcopy(l1_clean["org:1"]), {"roles": ["viewer"]})

    def test_fenced_lease_rejects_stale_fill_l1_poison_token_reuse_and_fenced_error_release(self):
        bad_redis = SimulatedRedis(cluster=True)
        bad_l1 = {}
        bad_redis.set("{org:123}:lease", "uuid-1", nx=True, px=2000)
        bad_redis.delete("{org:123}", "{org:123}:lease")
        bad_redis.set("{org:123}", "v7", px=60_000)
        bad_l1["{org:123}"] = "v7"
        self.assertEqual(bad_redis.get("{org:123}"), "v7")
        self.assertEqual(bad_l1["{org:123}"], "v7")

        reuse_redis = SimulatedRedis(cluster=True)
        reuse_redis.set("{org:123}:lease", "1", nx=True, px=2000)
        reuse_redis.delete("{org:123}", "{org:123}:lease")
        reuse_redis.set("{org:123}:lease", "1", nx=True, px=2000)
        self.assertEqual(reuse_redis.eval_fenced_fill("{org:123}", "{org:123}:lease", "1", "v7", 60_000), 1)
        self.assertEqual(reuse_redis.get("{org:123}"), "v7")

        redis = SimulatedRedis(cluster=True)
        l1 = {}
        val_k, lease_k = "{org:123}", "{org:123}:lease"
        self.assertTrue(redis.set(lease_k, "uuid-1", nx=True, px=2000))
        redis.delete(val_k, lease_k)
        self.assertTrue(redis.set(lease_k, "uuid-2", nx=True, px=2000))
        stored = redis.eval_fenced_fill(val_k, lease_k, "uuid-1", "v7", 60_000)
        self.assertEqual(stored, 0)
        if stored == 1:
            l1[val_k] = "v7"
        self.assertNotIn(val_k, l1)
        self.assertIsNone(redis.get(val_k))
        self.assertEqual(redis.get(lease_k), "uuid-2")
        self.assertEqual(redis.eval_fenced_fill(val_k, lease_k, "uuid-2", "v8", 60_000), 1)
        l1[val_k] = "v8"
        self.assertEqual(redis.get(val_k), "v8")
        self.assertEqual(l1[val_k], "v8")

        redis.delete(val_k, lease_k)
        self.assertTrue(redis.set(lease_k, "uuid-fast-err", nx=True, px=2000))
        redis.advance(10)
        self.assertEqual(redis.eval_fenced_release(lease_k, "uuid-fast-err"), 1)
        self.assertIsNone(redis.get(lease_k))

        self.assertTrue(redis.set(lease_k, "uuid-slow-a", nx=True, px=2000))
        redis.advance(2100)
        self.assertTrue(redis.set(lease_k, "uuid-winner-b", nx=True, px=2000))
        self.assertEqual(redis.eval_fenced_release(lease_k, "uuid-slow-a"), 0)
        self.assertEqual(redis.get(lease_k), "uuid-winner-b")

    def test_waiter_jittered_backoff_fails_fast_without_origin_stampede(self):
        def run_waiters(fail_fast, fill_at_ms=None, lease_ttl_ms=2000):
            redis = SimulatedRedis(cluster=True)
            val_k, lease_k = "{org:123}", "{org:123}:lease"
            self.assertTrue(redis.set(lease_k, "uuid-1", nx=True, px=lease_ttl_ms))
            rng = random.Random(42)
            origin_calls = 1
            deadline = 150
            waiters = [{"next_poll": 0, "outcome": None} for _ in range(20)]
            steps = []
            filled = False

            while True:
                pending_times = [w["next_poll"] for w in waiters if w["outcome"] is None]
                if not pending_times:
                    break
                next_t = min(pending_times)
                if fill_at_ms is not None and not filled and fill_at_ms <= next_t:
                    redis.advance(fill_at_ms - redis.now_ms)
                    self.assertEqual(redis.eval_fenced_fill(val_k, lease_k, "uuid-1", "v8", 60_000), 1)
                    filled = True
                if next_t > redis.now_ms:
                    redis.advance(next_t - redis.now_ms)

                for w in waiters:
                    if w["outcome"] is not None or w["next_poll"] != redis.now_ms:
                        continue
                    hit = redis.get(val_k)
                    if hit is not None:
                        w["outcome"] = hit
                    elif redis.now_ms >= deadline:
                        if fail_fast:
                            w["outcome"] = "503"
                        else:
                            origin_calls += 1
                            w["outcome"] = "v8_from_origin"
                    else:
                        step = rng.randint(15, 45)
                        steps.append(step)
                        w["next_poll"] = min(deadline, redis.now_ms + step)

            return origin_calls, [w["outcome"] for w in waiters], steps, redis.now_ms

        bad_calls, bad_outcomes, _, bad_clock = run_waiters(fail_fast=False)
        self.assertEqual(bad_calls, 21)
        self.assertEqual(bad_outcomes, ["v8_from_origin"] * 20)
        self.assertEqual(bad_clock, 150)

        good_calls, good_outcomes, steps, good_clock = run_waiters(fail_fast=True)
        self.assertEqual(good_calls, 1)
        self.assertEqual(good_outcomes, ["503"] * 20)
        self.assertEqual(good_clock, 150)
        self.assertGreater(len(set(steps)), 5)

        ok_calls, ok_outcomes, _, ok_clock = run_waiters(fail_fast=True, fill_at_ms=60)
        self.assertEqual(ok_calls, 1)
        self.assertEqual(ok_outcomes, ["v8"] * 20)
        self.assertLess(ok_clock, 150)

    def test_lease_ttl_shorter_than_db_latency_causes_livelock_and_metric_disambiguation(self):
        def simulate(lease_ttl_ms, db_latency_ms, writer_del_at_first=False):
            redis = SimulatedRedis(cluster=True)
            val_k, lease_k = "{org:123}", "{org:123}:lease"
            db_calls, cache_lease_expired_before_fill, cache_stale_set_rejected = 0, 0, 0
            for i in range(4):
                if redis.get(val_k) is not None:
                    continue
                token = f"uuid-{i}"
                start_ms = redis.now_ms
                self.assertTrue(redis.set(lease_k, token, nx=True, px=lease_ttl_ms))
                db_calls += 1
                if writer_del_at_first and i == 0:
                    redis.delete(val_k, lease_k)
                redis.advance(db_latency_ms)
                elapsed_ms = redis.now_ms - start_ms
                stored = redis.eval_fenced_fill(val_k, lease_k, token, "v8", 60_000)
                if stored == 0:
                    if elapsed_ms >= lease_ttl_ms:
                        cache_lease_expired_before_fill += 1
                    else:
                        cache_stale_set_rejected += 1
            return redis.get(val_k), db_calls, cache_lease_expired_before_fill, cache_stale_set_rejected

        self.assertEqual(simulate(lease_ttl_ms=200, db_latency_ms=400), (None, 4, 4, 0))
        self.assertEqual(simulate(lease_ttl_ms=1000, db_latency_ms=400), ("v8", 1, 0, 0))
        self.assertEqual(simulate(lease_ttl_ms=1000, db_latency_ms=400, writer_del_at_first=True), ("v8", 2, 0, 1))

    def test_transactional_outbox_crash_recovery_and_non_sliding_ttl_safety_net(self):
        bad_redis = SimulatedRedis(cluster=True)
        bad_redis.set("{org:123}", "v7", px=5_000)
        bad_redis.advance(3_000)
        self.assertEqual(bad_redis.get("{org:123}", sliding_ttl_ms=5_000), "v7")
        bad_redis.advance(3_000)
        self.assertEqual(bad_redis.get("{org:123}", sliding_ttl_ms=5_000), "v7")

        redis = SimulatedRedis(cluster=True)
        val_k, lease_k = "{org:123}", "{org:123}:lease"
        redis.set(val_k, "v7", px=5_000)
        outbox = [(val_k, lease_k)]
        redis.advance(3_000)
        self.assertEqual(redis.get(val_k), "v7")
        redis.advance(2_000)
        self.assertIsNone(redis.get(val_k))

        redis.set(val_k, "v7", px=60_000)
        redis.set(lease_k, "stale-tok", nx=True, px=2_000)
        for _ in range(2):
            for vk, lk in outbox:
                redis.delete(vk, lk)
        self.assertIsNone(redis.get(val_k))
        self.assertIsNone(redis.get(lease_k))

    def test_read_replica_lag_repoisons_cache_vs_primary_or_lsn_guard(self):
        def run(strategy):
            redis = SimulatedRedis(cluster=True)
            val_k, lease_k = "{org:123}", "{org:123}:lease"
            primary = {"val": "v8", "lsn": 2}
            replica = {"val": "v7", "lsn": 1}
            min_required_lsn = 2
            self.assertTrue(redis.set(lease_k, "uuid-fresh", nx=True, px=2000))
            if strategy == "lagging_replica":
                redis.eval_fenced_fill(val_k, lease_k, "uuid-fresh", replica["val"], 3_600_000)
            elif strategy == "primary":
                redis.eval_fenced_fill(val_k, lease_k, "uuid-fresh", primary["val"], 3_600_000)
            elif strategy == "lsn_checked_replica":
                chosen = replica["val"] if replica["lsn"] >= min_required_lsn else primary["val"]
                redis.eval_fenced_fill(val_k, lease_k, "uuid-fresh", chosen, 3_600_000)
            redis.advance(50)
            replica = dict(primary)
            return redis.get(val_k)

        self.assertEqual(run("lagging_replica"), "v7")
        self.assertEqual(run("primary"), "v8")
        self.assertEqual(run("lsn_checked_replica"), "v8")

    def test_invariant_splitting_revoked_admin_isolated_from_long_ttl_display_blob(self):
        bad_redis = SimulatedRedis(cluster=True)
        bad_redis.set("{org:1}:blob", {"name": "Acme Corp", "admin_active": True}, px=3_600_000)
        bad_redis.advance(60_000)
        self.assertTrue(bad_redis.get("{org:1}:blob")["admin_active"])

        redis = SimulatedRedis(cluster=True)
        redis.set("{org:1}:display", "Acme Corp", px=3_600_000)
        redis.set("{org:1}:security", "active", px=5_000)
        redis.advance(5_000)
        self.assertIsNone(redis.get("{org:1}:security"))
        self.assertEqual(redis.get("{org:1}:display"), "Acme Corp")

        redis.set("{org:1}:security", "active", px=5_000)
        redis.delete("{org:1}:security")
        self.assertIsNone(redis.get("{org:1}:security"))
        self.assertEqual(redis.get("{org:1}:display"), "Acme Corp")

    def test_load_bearing_cache_outage_littles_law_bulkhead_and_503_shedding(self):
        db_pool_size = 100
        self.assertLess((50_000 * 0.01) * 0.005, db_pool_size)
        self.assertGreater((50_000 * 1.0) * 0.200, db_pool_size * 50)

        def simulate_outage(rebuild_cap):
            used_rebuilds, used_writes = 0, 0
            rebuilds_admitted, rebuilds_shed, writes_ok, writes_failed = 0, 0, 0, 0
            for _ in range(100):
                if (used_rebuilds + used_writes) < db_pool_size and used_rebuilds < rebuild_cap:
                    used_rebuilds += 1
                    rebuilds_admitted += 1
                else:
                    rebuilds_shed += 1
            for _ in range(20):
                if (used_rebuilds + used_writes) < db_pool_size:
                    used_writes += 1
                    writes_ok += 1
                else:
                    writes_failed += 1
            return rebuilds_admitted, rebuilds_shed, writes_ok, writes_failed

        self.assertEqual(simulate_outage(rebuild_cap=db_pool_size), (100, 0, 0, 20))
        self.assertEqual(simulate_outage(rebuild_cap=20), (20, 80, 20, 0))

    def test_cache_penetration_negative_sentinel_and_create_race_fencing(self):
        NEG = "__NEG_NOT_FOUND__"

        def run_penetration(cache_negatives):
            redis = SimulatedRedis(cluster=True)
            db, db_reads, seq = {}, 0, 0
            for _ in range(50):
                org_id = "org:missing"
                val_k, lease_k = f"{{{org_id}}}", f"{{{org_id}}}:lease"
                hit = redis.get(val_k)
                if hit == NEG:
                    continue
                if hit is not None:
                    continue
                seq += 1
                tok = f"uuid-{seq}"
                self.assertTrue(redis.set(lease_k, tok, nx=True, px=1000))
                db_reads += 1
                row = db.get(org_id)
                if row is None:
                    if cache_negatives:
                        self.assertEqual(redis.eval_fenced_fill(val_k, lease_k, tok, NEG, 10_000), 1)
                    else:
                        self.assertEqual(redis.eval_fenced_release(lease_k, tok), 1)
            return db_reads

        self.assertEqual(run_penetration(cache_negatives=False), 50)
        self.assertEqual(run_penetration(cache_negatives=True), 1)

        redis = SimulatedRedis(cluster=True)
        self.assertIsNone(re.fullmatch(r"org:[a-z0-9_-]{1,32}", "../bad key!!"))

        val_k, lease_k = "{org:race}", "{org:race}:lease"
        self.assertTrue(redis.set(lease_k, "uuid-miss-1", nx=True, px=1000))
        redis.delete(val_k, lease_k)
        self.assertEqual(redis.eval_fenced_fill(val_k, lease_k, "uuid-miss-1", NEG, 10_000), 0)
        self.assertIsNone(redis.get(val_k))

        self.assertTrue(redis.set(lease_k, "uuid-miss-2", nx=True, px=1000))
        self.assertEqual(redis.eval_fenced_fill(val_k, lease_k, "uuid-miss-2", NEG, 10_000), 1)
        self.assertEqual(redis.get(val_k), NEG)
        redis.delete(val_k, lease_k)
        self.assertIsNone(redis.get(val_k))

    def test_hot_key_single_shard_saturation_and_l1_relief(self):
        key = "{org:global}"
        slot = redis_hash_slot(key)

        def shard_load(num_shards, use_l1=False):
            counts = [0] * num_shards
            l1 = {}
            for t_s in range(10):
                for i in range(100):
                    server = i % 10
                    if use_l1 and server in l1 and t_s < l1[server][1]:
                        continue
                    counts[slot % num_shards] += 1
                    if use_l1:
                        l1[server] = ("v8", t_s + 2)
            return counts

        load_4 = shard_load(4, use_l1=False)
        load_16 = shard_load(16, use_l1=False)
        self.assertEqual(max(load_4), 1000)
        self.assertEqual(max(load_16), 1000)
        self.assertEqual(sum(1 for c in load_16 if c > 0), 1)

        load_l1 = shard_load(16, use_l1=True)
        self.assertEqual(max(load_l1), 50)

    def test_eviction_domain_isolation_and_volatile_lru_lease_churn_fails_closed(self):
        shared_bad = SimulatedRedis(max_keys=2, policy="allkeys-lru", cluster=True)
        shared_bad.set("session:u1", "active", px=3_600_000)
        shared_bad.set("ratelimit:u1", "5", px=60_000)
        shared_bad.set("{blob:1}", "payload", px=60_000)
        shared_bad.set("{blob:2}", "payload", px=60_000)
        self.assertIsNone(shared_bad.get("session:u1"))
        self.assertIsNone(shared_bad.get("ratelimit:u1"))

        disposable_lru = SimulatedRedis(max_keys=2, policy="allkeys-lru", cluster=True)
        stateful_noevict = SimulatedRedis(max_keys=10, policy="noeviction", cluster=True)
        stateful_noevict.set("session:u1", "active", px=3_600_000)
        stateful_noevict.set("ratelimit:u1", "5", px=60_000)
        for i in range(5):
            disposable_lru.set(f"{{blob:{i}}}", "payload", px=60_000)
        self.assertGreater(disposable_lru.evicted_keys, 0)
        self.assertEqual(stateful_noevict.evicted_keys, 0)
        self.assertEqual(stateful_noevict.get("session:u1"), "active")
        self.assertEqual(stateful_noevict.get("ratelimit:u1"), "5")

        shared_vol_sessions = SimulatedRedis(max_keys=2, policy="volatile-lru", cluster=True)
        shared_vol_sessions.set("session:u1", "active", px=3_600_000)
        shared_vol_sessions.set("ratelimit:u1", "5", px=60_000)
        shared_vol_sessions.set("{blob:1}", "payload", px=60_000)
        shared_vol_sessions.set("{blob:2}", "payload", px=60_000)
        self.assertIsNone(shared_vol_sessions.get("session:u1"))
        self.assertIsNone(shared_vol_sessions.get("ratelimit:u1"))

        shared_volatile = SimulatedRedis(max_keys=2, policy="volatile-lru", cluster=True)
        self.assertTrue(shared_volatile.set("{org:1}:lease", "tok-1", nx=True, px=5_000))
        shared_volatile.set("{blob:1}", "x", px=60_000)
        shared_volatile.set("{blob:2}", "y", px=60_000)
        self.assertIn("{org:1}:lease", shared_volatile.evicted_names)
        self.assertEqual(shared_volatile.eval_fenced_fill("{org:1}", "{org:1}:lease", "tok-1", "stale", 60_000), 0)
        self.assertIsNone(shared_volatile.get("{org:1}"))

    def test_high_cardinality_random_missing_ids_miss_budget_rate_limit(self):
        NEG = "__NEG_NOT_FOUND__"

        def run_random_flood(miss_budget=None, total_budget=None):
            redis = SimulatedRedis(max_keys=10, policy="allkeys-lru", cluster=True)
            db = {"org:real": {"name": "Acme"}}
            redis.set("{org:real}", db["org:real"], px=60_000)
            miss_counts, total_counts = {}, {}
            attacker_db, healthy_db, attacker_429, healthy_429, healthy_200 = 0, 0, 0, 0, 0

            def lookup(caller, org_id):
                nonlocal attacker_db, healthy_db, attacker_429, healthy_429, healthy_200
                if total_budget is not None and total_counts.get(caller, 0) >= total_budget:
                    if caller == "attacker":
                        attacker_429 += 1
                    else:
                        healthy_429 += 1
                    return 429
                if miss_budget is not None and miss_counts.get(caller, 0) >= miss_budget:
                    if caller == "attacker":
                        attacker_429 += 1
                    else:
                        healthy_429 += 1
                    return 429
                total_counts[caller] = total_counts.get(caller, 0) + 1
                val_k = f"{{{org_id}}}"
                hit = redis.get(val_k)
                if hit == NEG:
                    return 404
                if hit is not None:
                    healthy_200 += 1
                    return 200
                if caller == "attacker":
                    attacker_db += 1
                else:
                    healthy_db += 1
                row = db.get(org_id)
                if row is None:
                    miss_counts[caller] = miss_counts.get(caller, 0) + 1
                    redis.set(val_k, NEG, px=10_000)
                    return 404
                redis.set(val_k, row, px=60_000)
                healthy_200 += 1
                return 200

            for i in range(50):
                lookup("attacker", f"org:rand-{i:04d}")
                if i % 10 == 0:
                    for _ in range(3):
                        lookup("healthy-user", "org:real")
            return attacker_db, healthy_db, attacker_429, healthy_429, healthy_200, "{org:real}" in redis.evicted_names

        bad_att_db, bad_hlth_db, bad_att_429, bad_hlth_429, _, bad_hot_evicted = run_random_flood()
        self.assertEqual(bad_att_db, 50)
        self.assertGreater(bad_hlth_db, 0)
        self.assertEqual(bad_att_429, 0)
        self.assertEqual(bad_hlth_429, 0)
        self.assertTrue(bad_hot_evicted)

        _, _, flat_att_429, flat_hlth_429, flat_200, _ = run_random_flood(total_budget=5)
        self.assertEqual(flat_att_429, 45)
        self.assertEqual(flat_hlth_429, 10)
        self.assertEqual(flat_200, 5)

        ok_att_db, ok_hlth_db, ok_att_429, ok_hlth_429, ok_200, ok_hot_evicted = run_random_flood(miss_budget=5)
        self.assertEqual(ok_att_db, 5)
        self.assertEqual(ok_hlth_db, 0)
        self.assertEqual(ok_att_429, 45)
        self.assertEqual(ok_hlth_429, 0)
        self.assertEqual(ok_200, 15)
        self.assertFalse(ok_hot_evicted)

    def test_scan_pollution_evicts_hot_set_under_lru_vs_lfu_and_scan_bypass(self):
        cold_store = {f"{{scan:{i}}}": f"cold-{i}" for i in range(20)}

        def run_scan(policy, max_keys, bypass_scan=False):
            redis = SimulatedRedis(max_keys=max_keys, policy=policy, cluster=True)
            hot_keys = [f"{{hot:{i}}}" for i in range(4)]
            for k in hot_keys:
                redis.set(k, "hot-val", px=60_000)
                for _ in range(5):
                    self.assertEqual(redis.get(k), "hot-val")
            scanned_ok = 0
            for k, val in cold_store.items():
                if bypass_scan:
                    if cold_store.get(k) == val:
                        scanned_ok += 1
                else:
                    redis.set(k, val, px=60_000)
                    if redis.get(k) == val:
                        scanned_ok += 1
            retained = sum(1 for k in hot_keys if redis.get(k) == "hot-val")
            return retained, redis.evicted_keys, scanned_ok

        self.assertEqual(run_scan("allkeys-lru", max_keys=5)[0], 0)
        self.assertEqual(run_scan("allkeys-lfu", max_keys=5)[0], 4)
        self.assertEqual(run_scan("allkeys-lfu", max_keys=4)[0], 3)
        self.assertEqual(run_scan("allkeys-lru", max_keys=4, bypass_scan=True), (4, 0, 20))
        zero_lfu = SimulatedRedis(max_keys=0, policy="allkeys-lfu", cluster=True)
        with self.assertRaises(OutOfMemoryError):
            zero_lfu.set("{k}", "v", px=1_000)

    def test_invalidation_fanout_normalized_keys_and_epoch_eviction_regression(self):
        n_users = 100

        denorm = SimulatedRedis(cluster=True)
        for i in range(n_users):
            denorm.set(f"{{user:{i}:perms}}", "v1", px=60_000)
        for i in range(40):
            denorm.delete(f"{{user:{i}:perms}}")
        stale_after_crash = sum(1 for i in range(n_users) if denorm.get(f"{{user:{i}:perms}}") == "v1")
        self.assertEqual(stale_after_crash, 60)

        bad_epoch_cache = SimulatedRedis(max_keys=3, policy="allkeys-lru", cluster=True)
        bad_epoch_cache.set("{role:editor:epoch}", 1, px=60_000)
        bad_epoch_cache.set("{user:0:perms:e1}", "v1", px=60_000)
        bad_epoch_cache.set("{role:editor:epoch}", 2, px=60_000)
        bad_epoch_cache.set("{blob:1}", "x", px=60_000)
        bad_epoch_cache.get("{user:0:perms:e1}")
        bad_epoch_cache.set("{blob:2}", "y", px=60_000)
        self.assertIsNone(bad_epoch_cache.get("{role:editor:epoch}"))
        regressed_epoch = bad_epoch_cache.get("{role:editor:epoch}") or 1
        self.assertEqual(bad_epoch_cache.get(f"{{user:0:perms:e{regressed_epoch}}}"), "v1")

        norm = SimulatedRedis(cluster=True)
        norm.set("{role:editor:perms}", "v1", px=60_000)
        for i in range(n_users):
            norm.set(f"{{user:{i}:role}}", "editor", px=60_000)
        deletes = norm.delete("{role:editor:perms}")
        self.assertEqual(deletes, 1)
        norm_db_rebuilds = 0
        for i in range(n_users):
            role = norm.get(f"{{user:{i}:role}}")
            perms_key, lease_key = f"{{role:{role}:perms}}", f"{{role:{role}:perms}}:lease"
            perms = norm.get(perms_key)
            if perms is None:
                if norm.set(lease_key, "tok-role-rebuild", nx=True, px=2_000):
                    norm_db_rebuilds += 1
                    self.assertEqual(norm.eval_fenced_fill(perms_key, lease_key, "tok-role-rebuild", "v2", 60_000), 1)
                perms = norm.get(perms_key)
            self.assertEqual(perms, "v2")
        self.assertEqual(norm_db_rebuilds, 1)

        val_cache = SimulatedRedis(max_keys=120, policy="allkeys-lfu", cluster=True)
        epoch_store = SimulatedRedis(max_keys=10, policy="noeviction", cluster=True)
        epoch_store.set("{role:editor:epoch}", 1)
        for i in range(n_users):
            val_cache.set(f"{{user:{i}:perms:e1}}", "v1", px=60_000)
        for _ in range(5):
            val_cache.get("{user:0:perms:e1}")
        epoch_store.set("{role:editor:epoch}", 2)
        for i in range(25):
            val_cache.set(f"{{blob:{i}}}", "noise", px=60_000)
        self.assertGreater(val_cache.evicted_keys, 0)
        self.assertEqual(val_cache.get("{user:0:perms:e1}"), "v1")
        self.assertEqual(epoch_store.evicted_keys, 0)
        cur_epoch = epoch_store.get("{role:editor:epoch}")
        self.assertEqual(cur_epoch, 2)
        epoch_db_misses = sum(1 for i in range(n_users) if val_cache.get(f"{{user:{i}:perms:e{cur_epoch}}}") is None)
        self.assertEqual(epoch_db_misses, n_users)

    def test_shadow_coherence_sampling_and_auth_fail_closed_during_primary_outage(self):
        redis = SimulatedRedis(cluster=True)
        primary = {"val": "v2", "committed_at_ms": 1_000}
        redis.set("{org:1}", "v1", px=60_000)
        grace_window_ms = 500

        def read_org():
            val = redis.get("{org:1}")
            if val is None:
                val = primary["val"]
                redis.set("{org:1}", val, px=60_000)
            return (200, val) if val is not None else (503, None)

        redis.advance(1_200)
        status, cached = read_org()
        self.assertEqual((status, cached), (200, "v1"))
        self.assertNotEqual(cached, primary["val"])
        mismatches_in_grace = int(cached != primary["val"] and (redis.now_ms - primary["committed_at_ms"]) > grace_window_ms)
        self.assertEqual(mismatches_in_grace, 0)

        redis.advance(3_800)
        http_200, http_5xx, mismatches_post_grace = 0, 0, 0
        for req_idx in range(100):
            code, hit = read_org()
            if code == 200:
                http_200 += 1
            else:
                http_5xx += 1
            if req_idx % 10 == 0:
                if hit != primary["val"] and (redis.now_ms - primary["committed_at_ms"]) > grace_window_ms:
                    mismatches_post_grace += 1
        self.assertEqual((http_200, http_5xx, mismatches_post_grace), (100, 0, 10))

        redis.delete("{org:1}")
        mismatches_after_repair = 0
        for req_idx in range(100):
            code, hit = read_org()
            self.assertEqual((code, hit), (200, "v2"))
            if req_idx % 10 == 0 and hit != primary["val"]:
                mismatches_after_repair += 1
        self.assertEqual(mismatches_after_repair, 0)

        auth_cache = SimulatedRedis(cluster=True)
        auth_primary = {"admin_active": False, "display_name": "Acme-live"}
        auth_cache.set("{org:1}:admin", {"active": True, "soft_exp_ms": 5_000}, px=60_000)
        auth_cache.set("{org:1}:display", {"name": "Acme", "soft_exp_ms": 5_000, "hard_exp_ms": 15_000}, px=60_000)
        primary_up = False
        auth_cache.advance(6_000)

        def check_admin(fail_closed):
            entry = auth_cache.get("{org:1}:admin")
            needs_refresh = entry is None or auth_cache.now_ms >= entry["soft_exp_ms"]
            if needs_refresh:
                if primary_up:
                    fresh = auth_primary["admin_active"]
                    auth_cache.set("{org:1}:admin", {"active": fresh, "soft_exp_ms": auth_cache.now_ms + 5_000}, px=60_000)
                    return (200, fresh)
                if fail_closed or entry is None:
                    return (503, False)
                return (200, entry["active"])
            return (200, entry["active"])

        def read_display():
            entry = auth_cache.get("{org:1}:display")
            needs_refresh = entry is None or auth_cache.now_ms >= entry["soft_exp_ms"]
            if needs_refresh:
                if primary_up:
                    fresh = auth_primary["display_name"]
                    auth_cache.set(
                        "{org:1}:display",
                        {"name": fresh, "soft_exp_ms": auth_cache.now_ms + 5_000, "hard_exp_ms": auth_cache.now_ms + 15_000},
                        px=60_000,
                    )
                    return (200, fresh)
                if entry is None or auth_cache.now_ms >= entry["hard_exp_ms"]:
                    return (503, None)
                return (200, entry["name"])
            return (200, entry["name"])

        self.assertEqual(check_admin(fail_closed=False), (200, True))
        self.assertEqual(check_admin(fail_closed=True), (503, False))
        self.assertEqual(read_display(), (200, "Acme"))
        auth_cache.advance(10_000)
        self.assertEqual(read_display(), (503, None))

        primary_up = True
        self.assertEqual(check_admin(fail_closed=True), (200, False))
        self.assertEqual(read_display(), (200, "Acme-live"))

    def test_bloom_filter_penetration_defense_and_stale_create_false_negative_tradeoff(self):
        m_bits = 2048

        def hashes(key: str):
            raw = key.encode("utf-8")
            h1 = crc16_xmodem(raw)
            h2 = crc16_xmodem(b"salt:" + raw)
            return [(h1 + i * (h2 | 1)) % m_bits for i in range(4)]

        bits = [0] * m_bits

        def bloom_add(key: str):
            for idx in hashes(key):
                bits[idx] = 1

        def bloom_maybe_contains(key: str) -> bool:
            return all(bits[idx] == 1 for idx in hashes(key))

        db = {f"org:{i}": f"val-{i}" for i in range(50)}
        for k in db:
            bloom_add(k)

        self.assertTrue(all(bloom_maybe_contains(k) for k in db))
        false_positives = sum(1 for i in range(500) if bloom_maybe_contains(f"org:absent-{i:04d}"))
        self.assertLess(false_positives, 25)

        db["org:brand-new"] = "live"
        self.assertFalse(bloom_maybe_contains("org:brand-new"))
        bloom_add("org:brand-new")
        self.assertTrue(bloom_maybe_contains("org:brand-new"))

        del db["org:brand-new"]
        self.assertTrue(bloom_maybe_contains("org:brand-new"))
        bits = [0] * m_bits
        for k in db:
            bloom_add(k)
        self.assertFalse(bloom_maybe_contains("org:brand-new"))

    def test_metastable_cold_start_jittered_retry_after_retry_budget_and_warm_standby_failover(self):
        def run_overload(use_retry_budget: bool, jitter_retry_after: bool, max_retries_per_req: int = 8):
            rng = random.Random(7)
            capacity = 25
            scheduled = {t: [] for t in range(35)}
            goodput_by_tick = []
            for t in range(15):
                fresh_count = 80 if t < 3 else 20
                attempts = [*([max_retries_per_req] * fresh_count), *scheduled[t]]
                effective_cap = capacity if len(attempts) <= capacity * 2 else 10
                served = min(effective_cap, len(attempts))
                goodput_by_tick.append(served)
                rejected = attempts[served:]
                eligible = [rem - 1 for rem in rejected if rem > 0]
                if use_retry_budget:
                    budget_cap = max(1, int(fresh_count * 0.15))
                    eligible = eligible[:budget_cap]
                for rem in eligible:
                    delay = rng.randint(1, 4) if jitter_retry_after else 1
                    scheduled[t + delay].append(rem)
            return goodput_by_tick

        self.assertEqual(run_overload(use_retry_budget=False, jitter_retry_after=False)[6:12], [10] * 6)

        def run_burst_wave(jitter_retry_after: bool):
            rng = random.Random(11)
            waves = {1: 0, 2: 0, 3: 0, 4: 0}
            for _ in range(60):
                d = rng.randint(1, 4) if jitter_retry_after else 1
                waves[d] += 1
            return min(25 if (25 + waves[tick]) <= 50 else 10 for tick in (1, 2, 3, 4))

        self.assertEqual(run_burst_wave(jitter_retry_after=False), 10)
        self.assertEqual(run_burst_wave(jitter_retry_after=True), 25)

        recovered = run_overload(use_retry_budget=True, jitter_retry_after=True)[6:12]
        self.assertTrue(all(g >= 20 for g in recovered))
        self.assertEqual(recovered[-2:], [20, 20])

        hot_keys = [f"{{org:{i}}}" for i in range(50)]
        warm_standby = SimulatedRedis(cluster=True)
        for k in hot_keys:
            warm_standby.set(k, "v1", px=60_000)
        recent_outbox_dels = [("{org:0}", "{org:0}:lease")]
        cold_replacement = SimulatedRedis(cluster=True)

        cold_misses = sum(1 for k in hot_keys if cold_replacement.get(k) is None)
        self.assertEqual(cold_misses, 50)

        self.assertEqual(warm_standby.get("{org:0}"), "v1")
        for vk, lk in recent_outbox_dels:
            warm_standby.delete(vk, lk)
        warm_misses = sum(1 for k in hot_keys if warm_standby.get(k) is None)
        self.assertEqual(warm_misses, 1)
        self.assertIsNone(warm_standby.get("{org:0}"))

    def test_async_barrier_stale_fill_off_relay_crash_flushall_chaos_and_revocation_canary(self):
        async def run_barrier(fenced: bool):
            redis = SimulatedRedis(cluster=True)
            l1 = {}
            db = {"val": "v1"}
            val_k, lease_k = "{org:barrier}", "{org:barrier}:lease"
            paused_before_publish = asyncio.Event()
            release_slow_reader = asyncio.Event()
            metrics = {"cache_lease_expired_before_fill": 0, "cache_stale_set_rejected": 0}

            async def slow_reader_a():
                t0 = redis.now_ms
                self.assertTrue(redis.set(lease_k, "tok-a", nx=True, px=2_000))
                snap = db["val"]
                paused_before_publish.set()
                await release_slow_reader.wait()
                elapsed = redis.now_ms - t0
                if not fenced:
                    redis.set(val_k, snap, px=60_000)
                    l1[val_k] = snap
                    return 1
                stored = redis.eval_fenced_fill(val_k, lease_k, "tok-a", snap, 60_000)
                if stored == 1:
                    l1[val_k] = snap
                elif elapsed >= 2_000:
                    metrics["cache_lease_expired_before_fill"] += 1
                else:
                    metrics["cache_stale_set_rejected"] += 1
                return stored

            task_a = asyncio.create_task(slow_reader_a())
            await paused_before_publish.wait()
            db["val"] = "v2"
            redis.delete(val_k, lease_k)
            redis.advance(50)
            self.assertTrue(redis.set(lease_k, "tok-b", nx=True, px=2_000))
            self.assertEqual(redis.eval_fenced_fill(val_k, lease_k, "tok-b", db["val"], 60_000), 1)
            l1[val_k] = "v2"

            release_slow_reader.set()
            res_a = await task_a
            return res_a, redis.get(val_k), l1.get(val_k), metrics

        self.assertEqual(asyncio.run(run_barrier(fenced=False))[:3], (1, "v1", "v1"))
        self.assertEqual(
            asyncio.run(run_barrier(fenced=True)),
            (0, "v2", "v2", {"cache_lease_expired_before_fill": 0, "cache_stale_set_rejected": 1}),
        )

        import sqlite3
        from contextlib import closing

        def run_revocation_canary(relay_delay_ms, l1_ttl_ms: int, horizon_ms: int = 10_000):
            with closing(sqlite3.connect(":memory:")) as sql_db:
                sql_db.execute("CREATE TABLE permissions(org_id TEXT PRIMARY KEY, active INTEGER)")
                sql_db.execute(
                    "CREATE TABLE outbox_events(id INTEGER PRIMARY KEY, cache_key TEXT, created_at_ms INTEGER, processed_at INTEGER)"
                )
                has_partial_idx = sqlite3.sqlite_version_info >= (3, 8, 0)
                if has_partial_idx:
                    sql_db.execute(
                        "CREATE INDEX idx_outbox_unprocessed ON outbox_events(created_at_ms) WHERE processed_at IS NULL"
                    )
                    plan = " ".join(
                        str(r)
                        for r in sql_db.execute(
                            "EXPLAIN QUERY PLAN SELECT MIN(created_at_ms) FROM outbox_events WHERE processed_at IS NULL"
                        ).fetchall()
                    )
                    self.assertIn("idx_outbox_unprocessed", plan)
                sql_db.execute("INSERT INTO permissions VALUES('org:canary', 1)")
                sql_db.commit()

                redis = SimulatedRedis(cluster=True)
                redis.set("{org:canary}", 1, px=30_000)
                l1_nodes = [
                    {"val": 1, "exp_ms": 1_000 + l1_ttl_ms},
                    {"val": 1, "exp_ms": 1_200},
                ]

                def gateway_read(node_idx: int):
                    l1_entry = l1_nodes[node_idx]
                    if l1_entry["val"] is not None and redis.now_ms < l1_entry["exp_ms"]:
                        return l1_entry["val"]
                    hit = redis.get("{org:canary}")
                    if hit is None:
                        hit = sql_db.execute("SELECT active FROM permissions WHERE org_id='org:canary'").fetchone()[0]
                        redis.set("{org:canary}", hit, px=30_000)
                    l1_entry["val"] = hit
                    l1_entry["exp_ms"] = redis.now_ms + l1_ttl_ms
                    return hit

                def oldest_unprocessed_age_ms():
                    row = sql_db.execute(
                        "SELECT MIN(created_at_ms) FROM outbox_events WHERE processed_at IS NULL"
                    ).fetchone()
                    return 0 if row[0] is None else (redis.now_ms - row[0])

                redis.advance(1_000)
                revoked_at_ms = redis.now_ms
                sql_db.execute("UPDATE permissions SET active=0 WHERE org_id='org:canary'")
                sql_db.execute(
                    "INSERT INTO outbox_events(cache_key, created_at_ms, processed_at) VALUES('{org:canary}', ?, NULL)",
                    (revoked_at_ms,),
                )
                sql_db.commit()

                peak_outbox_lag_ms = 0
                observed_revoked_at_ms = None
                for _ in range(horizon_ms // 100):
                    redis.advance(100)
                    peak_outbox_lag_ms = max(peak_outbox_lag_ms, oldest_unprocessed_age_ms())
                    still_active = max(gateway_read(0), gateway_read(1))
                    if still_active == 0 and observed_revoked_at_ms is None:
                        observed_revoked_at_ms = redis.now_ms
                        break
                    if relay_delay_ms is not None and (redis.now_ms - revoked_at_ms) >= relay_delay_ms:
                        for row_id, ck in sql_db.execute(
                            "SELECT id, cache_key FROM outbox_events WHERE processed_at IS NULL"
                        ).fetchall():
                            redis.delete(ck, f"{ck}:lease")
                            sql_db.execute("UPDATE outbox_events SET processed_at=? WHERE id=?", (redis.now_ms, row_id))
                        sql_db.commit()

                ttr_ms = None if observed_revoked_at_ms is None else (observed_revoked_at_ms - revoked_at_ms)
                return ttr_ms, peak_outbox_lag_ms, oldest_unprocessed_age_ms()

        off_ttr, off_peak_lag, off_end_lag = run_revocation_canary(relay_delay_ms=None, l1_ttl_ms=1_000, horizon_ms=10_000)
        self.assertIsNone(off_ttr)
        self.assertEqual((off_peak_lag, off_end_lag), (10_000, 10_000))
        stalled_ttr, stalled_lag, _ = run_revocation_canary(relay_delay_ms=3_500, l1_ttl_ms=1_000)
        self.assertGreater(stalled_ttr, 3_000)
        self.assertGreater(stalled_lag, 3_000)
        combined_ttr, combined_lag, _ = run_revocation_canary(relay_delay_ms=300, l1_ttl_ms=2_900)
        self.assertLessEqual(combined_lag, 300)
        self.assertGreater(combined_ttr, 3_000)
        ok_ttr, _, ok_final_lag = run_revocation_canary(relay_delay_ms=300, l1_ttl_ms=1_000)
        self.assertGreaterEqual(ok_ttr, 1_000)
        self.assertLessEqual(ok_ttr, 1_500)
        self.assertEqual(ok_final_lag, 0)

        def run_flushall_chaos(rebuild_cap: int, retry_budget_ratio):
            chaos_redis = SimulatedRedis(cluster=True)
            keys = [f"{{org:{i}}}" for i in range(90)]
            for k in keys:
                chaos_redis.set(k, "warm", px=60_000)
            chaos_redis.flushall()
            self.assertEqual((len(chaos_redis.data), len(chaos_redis.freq)), (0, 0))

            pool_total = 25
            retry_queue = []
            writes_per_tick = []
            for tick in range(3):
                batch = [*keys[tick * 30 : (tick + 1) * 30], *retry_queue]
                retry_queue = []
                in_use_rebuilds = 0
                shed_keys = []
                for k in batch:
                    if chaos_redis.get(k) is not None:
                        continue
                    if in_use_rebuilds < min(pool_total, rebuild_cap):
                        in_use_rebuilds += 1
                        chaos_redis.set(k, "rebuilt", px=60_000)
                    else:
                        shed_keys.append(k)
                free_for_writes = max(0, pool_total - in_use_rebuilds)
                writes_per_tick.append(min(10, free_for_writes))
                if retry_budget_ratio is None:
                    retry_queue.extend(shed_keys)
                else:
                    retry_queue.extend(shed_keys[: max(1, int(30 * retry_budget_ratio))])
            return writes_per_tick, len(chaos_redis.data)

        bad_writes, _ = run_flushall_chaos(rebuild_cap=25, retry_budget_ratio=None)
        self.assertEqual(bad_writes, [0, 0, 0])
        good_writes, warmed = run_flushall_chaos(rebuild_cap=15, retry_budget_ratio=0.15)
        self.assertEqual(good_writes, [10, 10, 10])
        self.assertEqual(warmed, 45)


if __name__ == "__main__":
    unittest.main()
