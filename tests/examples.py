import asyncio
from collections import Counter, OrderedDict
from concurrent.futures import Future
from contextlib import closing
from copy import deepcopy
from sqlite3 import connect, IntegrityError


def page(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE item(id INTEGER PRIMARY KEY)")
        db.executemany("INSERT INTO item VALUES(?)", [(1,), (5,), (8,), (9,), (12,)])
        seen, cursor = [], 0
        while True:
            rows = [r[0] for r in db.execute("SELECT id FROM item WHERE id>? ORDER BY id LIMIT 3", (cursor,))]
            seen.extend(rows[:2])
            if len(rows) < 3:
                return seen
            cursor = rows[1 if guard else 2]


def membership(guard):
    with closing(connect(":memory:")) as db:
        key = "member, project_id" if guard else "member, project_id, role"
        db.execute(f"CREATE TABLE current(member TEXT, project_id TEXT, role TEXT, UNIQUE({key}))")
        db.executemany("INSERT INTO current VALUES(?,?,?)", [("Jo", "A", "editor"), ("Jo", "B", "viewer")])
        try:
            db.execute("INSERT INTO current VALUES('Jo','A','viewer')")
        except IntegrityError:
            pass
        return list(db.execute("SELECT project_id, role FROM current ORDER BY project_id, role"))


def lease(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE job(id INTEGER PRIMARY KEY, epoch INTEGER, result TEXT)")
        db.execute("INSERT INTO job VALUES(1,1,NULL)")
        old = db.execute("SELECT epoch FROM job WHERE id=1").fetchone()[0]
        db.execute("UPDATE job SET epoch=2, result='B' WHERE id=1")
        if guard:
            db.execute("UPDATE job SET result='A' WHERE id=1 AND epoch=?", (old,))
        else:
            db.execute("UPDATE job SET result='A' WHERE id=1")
        return db.execute("SELECT result FROM job WHERE id=1").fetchone()[0]


def scan(guard):
    active = {"Ada", "Bo"}
    history = []
    for received, complete in [({"Ada"}, False), ({"Ada"}, True)]:
        if complete or not guard:
            active.intersection_update(received)
        history.append("Bo" in active)
    return history


def ledger(guard):
    accepted, delivered = "ABC", "AAC"
    if not guard:
        return len(accepted) == len(delivered)
    return Counter(accepted) == Counter(delivered)


def loading(guard):
    state = {"current": None, "busy": False, "value": None}
    def start():
        pending = Future()
        state.update(current=pending, busy=True)
        def finish(done):
            if state["current"] is done:
                state["value"] = done.result()
            if not guard or state["current"] is done:
                state["busy"] = False
        pending.add_done_callback(finish)
        return pending
    first, second = start(), start()
    first.set_result("A")
    during = state["busy"]
    second.set_result("B")
    return during, state["busy"], state["value"]


def replay(guard):
    receipts = {}
    for batch in ("AB", "CB"):
        for pos, item in enumerate(batch):
            receipts.setdefault(item if guard else pos, item)
    return sorted(receipts.values())


def poll(bound, pair):
    polls = [([(7, 102), (9, 103)], 8), ([(7, 102), (8, 101), (9, 103)], 10)]
    place = (lambda r: r) if pair else (lambda r: r[1])
    seen, cursor = [], (0, 0) if pair else 0
    for visible, oldest_open in polls:
        ready = sorted((r for r in visible if place(r) > cursor and (not bound or r[0] < oldest_open)), key=place)
        cursor = place(ready[-1]) if ready else cursor
        seen.extend(r[1] for r in ready)
    return seen


def booking(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE booking(room INTEGER, start INTEGER, stop INTEGER, UNIQUE(room, start))")
        if guard:
            db.execute("""CREATE TRIGGER no_overlap BEFORE INSERT ON booking
                WHEN EXISTS(SELECT 1 FROM booking WHERE room=NEW.room AND start<NEW.stop AND NEW.start<stop)
                BEGIN SELECT RAISE(ABORT, 'overlap'); END""")
        for row in [(42, 600, 660), (42, 630, 690), (43, 630, 690), (42, 660, 720)]:
            try:
                db.execute("INSERT INTO booking VALUES(?,?,?)", row)
            except IntegrityError:
                pass
        return list(db.execute("SELECT room, start FROM booking ORDER BY room, start"))


def invalidate(guard):
    source, cache = {"org": "v7"}, {"org": "v7"}
    def read():
        return cache.setdefault("org", source["org"])
    steps = [lambda: cache.pop("org", None), read, lambda: source.update(org="v8")]
    if guard:
        steps = [steps[2], steps[1], steps[0]]
    for step in steps:
        step()
    return read()


def reclaim(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE job(id INTEGER PRIMARY KEY, worker TEXT, attempt INTEGER, result TEXT)")
        db.execute("INSERT INTO job VALUES(1,NULL,0,NULL)")
        claims = []
        for worker in "ABA":
            db.execute("UPDATE job SET worker=?, attempt=attempt+1 WHERE id=1", (worker,))
            claims.append(db.execute("SELECT worker, attempt FROM job WHERE id=1").fetchone())
        changed = []
        for worker, attempt in (claims[0], claims[2]):
            sql = "UPDATE job SET result=? WHERE id=1 AND result IS NULL AND worker=?"
            args = [f"attempt {attempt}", worker]
            if guard:
                sql, args = sql + " AND attempt=?", [*args, attempt]
            changed.append(db.execute(sql, args).rowcount)
        return changed, db.execute("SELECT result FROM job WHERE id=1").fetchone()[0]


def singleflight_cancel(guard):
    async def run():
        started, release = asyncio.Event(), asyncio.Event()
        in_flight = {}

        async def fetch():
            started.set()
            await release.wait()
            return "v1"

        async def get(key):
            if key not in in_flight:
                task = asyncio.create_task(fetch())
                def _cleanup(done):
                    in_flight.pop(key, None)
                    if not done.cancelled():
                        done.exception()
                task.add_done_callback(_cleanup)
                in_flight[key] = task
            shared = in_flight[key]
            if guard:
                return await asyncio.shield(shared)
            try:
                return await shared
            except asyncio.CancelledError:
                shared.cancel()
                raise

        c1 = asyncio.create_task(get("org:1"))
        await started.wait()
        c2 = asyncio.create_task(get("org:1"))
        await asyncio.sleep(0)
        c1.cancel()
        try:
            r1 = await c1
        except asyncio.CancelledError:
            r1 = "cancelled"
        release.set()
        try:
            r2 = await c2
        except asyncio.CancelledError:
            r2 = "cancelled"
        await asyncio.sleep(0)
        return r1, r2, len(in_flight) == 0

    return asyncio.run(run())


def failed_parallel_call(guard):
    async def run():
        release, finished = asyncio.Event(), []

        async def fail():
            raise ConnectionError

        async def send(name):
            await release.wait()
            finished.append(name)

        calls = [asyncio.create_task(call) for call in (send("A"), fail(), send("C"))]
        try:
            await asyncio.gather(*calls)
        except ConnectionError:
            if guard:
                for call in calls:
                    call.cancel()
        release.set()
        await asyncio.wait(calls)
        return finished

    return asyncio.run(run())


def singleflight_cleanup(guard):
    in_flight, attempts = {}, 0

    def get(key):
        nonlocal attempts
        if key not in in_flight:
            fut = Future()
            in_flight[key] = fut
            attempts += 1
            try:
                if attempts == 1:
                    raise RuntimeError("origin down")
                fut.set_result("v1")
            except RuntimeError as exc:
                fut.set_exception(exc)
            finally:
                if guard:
                    in_flight.pop(key, None)
        else:
            fut = in_flight[key]
        return fut.result()

    outcomes = []
    for _ in range(2):
        try:
            outcomes.append(get("org:1"))
        except RuntimeError:
            outcomes.append("error")
    return outcomes


def shared_mutation(guard):
    cached = {"org": "acme", "roles": ["viewer"]}
    read = (lambda: deepcopy(cached)) if guard else (lambda: cached)
    first, second = read(), read()
    first["roles"].append("admin")
    return list(second["roles"])


def fenced_lease_fill(guard):
    store = {}
    key, lease_key = "{org:1}", "{org:1}:lease"
    token = "tok-1"
    store[lease_key] = token
    stale_read = "v7"
    db_val = "v8"
    store.pop(key, None)
    store.pop(lease_key, None)
    if guard:
        if store.get(lease_key) == token:
            store[key] = stale_read
            store.pop(lease_key, None)
    else:
        store[key] = stale_read
    return store.get(key, db_val)


def waiter_fallthrough(guard):
    cache, lease_exp, db_ready_at, wait_deadline = {}, 2000, 300, 150
    db_calls, shed = 1, 0
    for poll_step in (40, 50, 55, 60):
        t, result = 0, None
        while t < wait_deadline:
            if t >= db_ready_at and "{org:1}" not in cache and t < lease_exp:
                cache["{org:1}"] = "v8"
            if "{org:1}" in cache:
                result = cache["{org:1}"]
                break
            t += poll_step
        if result is None:
            if guard:
                shed += 1
            else:
                db_calls += 1
    return db_calls, shed


def lease_livelock(guard):
    db_latency, lease_ttl = 300, (1000 if guard else 200)
    value, value_exp = None, -1
    lease_token, lease_exp = None, -1
    now, db_calls, expired_rejections = 0, 0, 0
    for seq in range(1, 4):
        if value is not None and now < value_exp:
            now += 310
            continue
        token = f"tok-{seq}"
        lease_token, lease_exp = token, now + lease_ttl
        db_calls += 1
        now += db_latency
        if lease_token == token and now < lease_exp:
            value, value_exp = "v8", now + 5000
            lease_token, lease_exp = None, -1
        else:
            expired_rejections += 1
        now += 10
    return value, db_calls, expired_rejections


def replica_repoison(guard):
    primary, replica = ("v8", 2), ("v7", 1)
    commit_lsn = 2
    store = {"{org:1}": "v7", "{org:1}:lease": "tok-old"}
    store.pop("{org:1}", None)
    store.pop("{org:1}:lease", None)
    store["{org:1}:lease"] = "tok-fresh"
    if guard:
        fetched = replica[0] if replica[1] >= commit_lsn else primary[0]
    else:
        fetched = replica[0]
    if store.get("{org:1}:lease") == "tok-fresh":
        store["{org:1}"] = fetched
        store.pop("{org:1}:lease", None)
    replica = primary
    return store["{org:1}"] if "{org:1}" in store else replica[0]


def negative_cache(mode, guard):
    sentinel = object()
    db, cache, db_calls = {}, {}, 0

    def read(k):
        nonlocal db_calls
        if k in cache:
            return None if cache[k] is sentinel else cache[k]
        db_calls += 1
        val = db.get(k)
        if val is not None:
            cache[k] = val
        elif guard or mode == "create":
            cache[k] = sentinel
        return val

    if mode == "penetration":
        results = [read("org:ghost") for _ in range(5)]
        return db_calls, results[-1]
    read("org:new")
    db["org:new"] = "v1"
    if guard:
        cache.pop("org:new", None)
    return read("org:new")


def eviction_isolation(guard):
    max_entries = 2
    cache_lru = OrderedDict()
    stateful = OrderedDict() if guard else cache_lru
    evicted_stateful = 0

    def put(store, k, v):
        nonlocal evicted_stateful
        store[k] = v
        store.move_to_end(k)
        if store is cache_lru and len(store) > max_entries:
            old_k, _ = store.popitem(last=False)
            if old_k.startswith("session:"):
                evicted_stateful += 1

    put(stateful, "session:u1", "active")
    put(cache_lru, "blob:1", "x")
    put(cache_lru, "blob:2", "y")
    return ("session:u1" in stateful), evicted_stateful


def scaling_ladder(guard):
    core_writes, audit_writes, node_write_cap = 3500, 4500, 5000
    if not guard:
        nodes = [core_writes + audit_writes] * 4
        return sum(w > node_write_cap for w in nodes), min(node_write_cap, nodes[0])
    nodes = [core_writes, audit_writes]
    return sum(w > node_write_cap for w in nodes), sum(min(node_write_cap, w) for w in nodes)


def sync_quorum(guard):
    required = 1 if guard else 2
    return [sum(up) >= required for up in ([True, False], [False, False])]


def monotonic_reads(guard):
    steps = [("r1", 500, ["p1", "p2"]), ("r2", 450, ["p1"]), ("r2", 510, ["p1", "p2"])]
    primary = (550, ["p1", "p2", "p3"])
    last_lsn, seen_counts = 0, []
    for _name, lsn, posts in steps:
        if guard:
            if lsn >= last_lsn:
                chosen, last_lsn = posts, lsn
            else:
                chosen, last_lsn = primary[1], max(last_lsn, primary[0])
        else:
            chosen, last_lsn = posts, lsn
        seen_counts.append(len(chosen))
    return seen_counts


def failover_id_reuse(guard):
    cache = {}
    alice_id = "ord_random_a" if guard else "1001"
    cache[f"order:{alice_id}"] = "alice-receipt"
    bob_id = "ord_random_b" if guard else str(1000 + 1)
    cached_hit = cache.get(f"order:{bob_id}")
    if cached_hit is None:
        cache[f"order:{bob_id}"] = "bob-receipt"
    return cache[f"order:{bob_id}"]


def split_brain_fence(guard):
    lease_expires_at, watchdog_fires_at, promote_at, write_at = 30, 25, 30, 32
    fenced_in_time = watchdog_fires_at < lease_expires_at <= promote_at and write_at >= watchdog_fires_at
    old_primary_writable = not (guard and fenced_in_time)
    new_primary_writable = promote_at >= lease_expires_at and write_at >= promote_at
    accepted_on = []
    if old_primary_writable:
        accepted_on.append("old-primary")
    if new_primary_writable:
        accepted_on.append("new-primary")
    return accepted_on


def celebrity_shard(guard):
    shard_cap = 1000
    shards = {"db-1": [("whale", 1200), ("quiet", 50)]}
    if guard:
        shards = {"db-dedicated": [("whale", 1200)], "db-1": [("quiet", 50)]}
    quiet_served = 0
    for workloads in shards.values():
        remaining = shard_cap
        for tenant, load in workloads:
            served = min(remaining, load)
            remaining -= served
            if tenant == "quiet":
                quiet_served = served
    return quiet_served


def cross_shard_lookup(guard):
    shards_up = {0: True, 1: True, 2: False, 3: True}
    shard_emails = {0: {"a@x.test"}, 1: set(), 2: set(), 3: set()}
    directory = {"a@x.test": 0}
    if not guard or "a@x.test" not in directory:
        shard_emails[3].add("a@x.test")
        directory.setdefault("a@x.test", 3)
    unique_across_shards = sum("a@x.test" in s for s in shard_emails.values()) == 1
    if guard:
        home = directory["a@x.test"]
        login_ok = shards_up[home] and ("a@x.test" in shard_emails[home])
    else:
        login_ok = all(shards_up.values()) and any("a@x.test" in s for s in shard_emails.values())
    return unique_across_shards, login_ok


def rebalance_movement(guard):
    keys = list(range(1000))
    if not guard:
        moved = sum((k % 4) != (k % 5) for k in keys)
    else:
        old_dir = {s: s // 25 for s in range(100)}
        new_dir = {s: (4 if s % 25 >= 20 else old_dir[s]) for s in range(100)}
        moved = sum(old_dir[k % 100] != new_dir[k % 100] for k in keys)
    return moved <= 220


def silent_zero_row_update(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE acct(id TEXT PRIMARY KEY, credits INTEGER)")
        db.executemany("INSERT INTO acct VALUES(?, ?)", [("A", 20), ("B", 0)])
        cur = db.execute("UPDATE acct SET credits = credits - 50 WHERE id = 'A' AND credits >= 50")
        if not guard or cur.rowcount == 1:
            db.execute("UPDATE acct SET credits = credits + 50 WHERE id = 'B'")
        return tuple(r[0] for r in db.execute("SELECT credits FROM acct ORDER BY id"))


def cross_shard_cdc_read_model(guard):
    n_shards, offset, limit = 8, 20, 5
    shards = [[(10_000 + (500 if s == 0 else 0) + j, f"s{s}-{j:02d}") for j in range(40)] for s in range(n_shards)]
    for s in shards:
        s.sort(reverse=True)
    if not guard:
        chunks = [s[: offset + limit] for s in shards]
        scanned = sum(len(c) for c in chunks)
        page = sorted([r for c in chunks for r in c], reverse=True)[offset : offset + limit]
        return scanned, len(page)
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE ev(ts INTEGER, id TEXT)")
        db.execute("CREATE INDEX idx_ev ON ev(ts DESC, id DESC)")
        db.executemany("INSERT INTO ev VALUES(?, ?)", [r for s in shards for r in s])
        a_ts, a_id = db.execute("SELECT ts, id FROM ev ORDER BY ts DESC, id DESC LIMIT 1 OFFSET ?", (offset - 1,)).fetchone()
        fetched = db.execute(
            "SELECT ts, id FROM ev WHERE (ts < ?) OR (ts = ? AND id < ?) ORDER BY ts DESC, id DESC LIMIT ?",
            (a_ts, a_ts, a_id, limit + 1),
        ).fetchall()
        return len(fetched), len(fetched[:limit])


def saturated_migration_catchup(guard):
    backlog, inflow, replay, max_wal = 50_000, (500 if guard else 10_000), 8_000, 100_000
    for _ in range(30):
        backlog = max(0, backlog + inflow - replay)
        if backlog > max_wal:
            return False
    return backlog == 0


def cross_shard_pending_ledger(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE coord(tid TEXT PRIMARY KEY, status TEXT)")
        db.execute("CREATE TABLE acct(id TEXT PRIMARY KEY, credits INTEGER)")
        db.execute("CREATE TABLE hold(tid TEXT PRIMARY KEY, amount INTEGER, status TEXT)")
        db.execute("CREATE TABLE credited(tid TEXT PRIMARY KEY)")
        db.execute("INSERT INTO coord VALUES('tx1', 'pending')")
        db.executemany("INSERT INTO acct VALUES(?, ?)", [("A", 60), ("B", 0)])
        db.execute("INSERT INTO hold VALUES('tx1', 40, 'pending')")
        db.execute("UPDATE coord SET status='committed' WHERE tid='tx1' AND status='pending'")
        abort_cas = db.execute("UPDATE coord SET status='aborted' WHERE tid='tx1' AND status='pending'").rowcount
        if not guard or abort_cas == 1:
            if db.execute("UPDATE hold SET status='aborted' WHERE tid='tx1' AND status='pending'").rowcount == 1:
                db.execute("UPDATE acct SET credits = credits + 40 WHERE id = 'A'")
        for _ in range(2):
            db.execute("UPDATE hold SET status='settled' WHERE tid='tx1' AND status='pending'")
            if db.execute("INSERT OR IGNORE INTO credited VALUES('tx1')").rowcount == 1:
                db.execute("UPDATE acct SET credits = credits + 40 WHERE id = 'B'")
        return tuple(r[0] for r in db.execute("SELECT credits FROM acct ORDER BY id"))


def regional_write_authority(guard):
    if not guard:
        us_seats, eu_seats = 1, 1
        granted = (us_seats > 0) + (eu_seats > 0)
        return granted
    home_seats, granted = 1, 0
    for _region in ("us-east", "eu-west"):
        if home_seats > 0:
            home_seats -= 1
            granted += 1
    return granted


def unmeasured_gap(guard):
    def account_for_wait(measured):
        gateway_wait = 2000
        intervals = {"upstream connect": 3, **measured}
        gap = gateway_wait - sum(intervals.values())
        owner = "unexplained" if guard else "database"
        intervals[owner] = intervals.get(owner, 0) + gap
        return intervals

    return account_for_wait({}), account_for_wait({"database": 1900})


def hidden_serializer_calls(guard):
    class Invoice:
        def __init__(self, number, customer_id, read_name):
            self.number, self.customer_id, self.read_name = number, customer_id, read_name

        @property
        def customer(self):
            return self.read_name(self.customer_id)

    def serialize(invoices):
        return [(invoice.number, invoice.customer) for invoice in invoices]

    def load_page(size, record_call):
        with closing(connect(":memory:")) as db:
            db.execute("CREATE TABLE customer(id INTEGER PRIMARY KEY, name TEXT)")
            db.execute("CREATE TABLE invoice(number INTEGER PRIMARY KEY, customer_id INTEGER)")
            db.executemany("INSERT INTO customer VALUES(?,?)", [(100 + n, f"customer {n}") for n in range(1, 41)])
            db.executemany("INSERT INTO invoice VALUES(?,?)", [(n, 100 + n) for n in range(1, 41)])
            db.set_trace_callback(record_call)

            def read_one(customer_id):
                return db.execute("SELECT name FROM customer WHERE id=?", (customer_id,)).fetchone()[0]

            rows = db.execute("SELECT number, customer_id FROM invoice ORDER BY number LIMIT ?", (size,)).fetchall()
            read_name = read_one
            if guard:
                wanted = [customer_id for _, customer_id in rows]
                marks = ",".join("?" * len(wanted))
                batch = db.execute(f"SELECT id, name FROM customer WHERE id IN ({marks})", wanted)
                read_name = dict(batch.fetchall()).__getitem__
            return serialize([Invoice(number, customer_id, read_name) for number, customer_id in rows])

    def measure(size):
        calls = []
        page = load_page(size, calls.append)
        return len(calls), page == [(n, f"customer {n}") for n in range(1, size + 1)]

    return [measure(size) for size in (20, 40)]


def last_permit(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE quota(used INTEGER)")
        db.execute("INSERT INTO quota VALUES(99)")
        seen = [db.execute("SELECT used FROM quota").fetchone()[0] for _ in range(2)]
        admitted = 0
        for used in seen:
            if guard:
                admitted += db.execute("UPDATE quota SET used=used+1 WHERE used<100").rowcount
            elif used < 100:
                db.execute("UPDATE quota SET used=used+1")
                admitted += 1
        return admitted, db.execute("SELECT used FROM quota").fetchone()[0]


def reopen_dependency(guard):
    dependency_up = [False, True, False, True, True, True]
    backlog, allowed, sends = 7, 1, []
    for up in dependency_up:
        sent = min(backlog, allowed)
        sends.append(sent)
        if up:
            backlog -= sent
            allowed = allowed * 2 if guard else backlog
        else:
            allowed = 1
    return sends, backlog


def crash_around_ack(guard):
    def deliver(db, crash_at):
        try:
            with db:
                fresh = db.execute("INSERT OR IGNORE INTO receipt VALUES('op-1')").rowcount
                if fresh or not guard:
                    db.execute("UPDATE account SET balance=balance+10")
                if crash_at == "before commit":
                    raise ConnectionError
            if crash_at == "before ack":
                raise ConnectionError
            return True
        except ConnectionError:
            return False

    balances = []
    for crash_at in ("before commit", "before ack"):
        with closing(connect(":memory:")) as db:
            db.execute("CREATE TABLE receipt(operation TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE account(balance INTEGER)")
            db.execute("INSERT INTO account VALUES(0)")
            db.commit()
            if not deliver(db, crash_at):
                deliver(db, None)
            balances.append(db.execute("SELECT balance FROM account").fetchone()[0])
    return balances


def replay_after_key_expiry(guard):
    def charges_after(first_request_arrived):
        key_lifetime, outage = 1, 2
        keys, charges = {}, []

        def charge(operation, day):
            if day - keys.get(operation, -key_lifetime) >= key_lifetime:
                charges.append(operation)
                keys[operation] = day

        if first_request_arrived:
            charge("order-1", 0)
        if not guard or "order-1" not in charges:
            charge("order-1", outage)
        return len(charges)

    return charges_after(True), charges_after(False)


def stuck_event(guard):
    def alerts(stuck_is_confirmed):
        now, deadline = 1000, 60
        with closing(connect(":memory:")) as db:
            db.execute("CREATE TABLE outbox(id INTEGER PRIMARY KEY, created INTEGER, claimed INTEGER, confirmed INTEGER)")
            db.execute("INSERT INTO outbox VALUES(1, 100, 110, ?)", (120 if stuck_is_confirmed else None,))
            db.executemany("INSERT INTO outbox VALUES(?,?,?,?)", [(i, 900 + i, 900 + i, 901 + i) for i in range(2, 99)])
            if guard:
                since = db.execute("SELECT MIN(created) FROM outbox WHERE confirmed IS NULL").fetchone()[0]
            else:
                since = db.execute("SELECT MAX(confirmed) FROM outbox").fetchone()[0]
            return since is not None and now - since > deadline

    return alerts(False), alerts(True)


def stopped_consumer(guard):
    def alerts(positions):
        now, deadline = 100, 20
        published = list(range(0, 100, 10))
        watched = positions if guard else {"publication": len(published)}
        return [name for name, done in watched.items()
                if any(now - at > deadline for at in published[done:])]

    return alerts({"analytics": 10, "email": 3}), alerts({"analytics": 10, "email": 10})


def redrive_after_crash(guard):
    def redrive(db, crash_after_effect):
        for (operation,) in db.execute("SELECT operation FROM dead ORDER BY operation").fetchall():
            try:
                with db:
                    db.execute("INSERT INTO effect VALUES(?)", (operation,))
                    if not guard:
                        db.commit()
                    if crash_after_effect:
                        raise ConnectionError
                    db.execute("DELETE FROM dead WHERE operation=?", (operation,))
            except ConnectionError:
                return

    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE dead(operation TEXT PRIMARY KEY)")
        db.execute("CREATE TABLE effect(operation TEXT)")
        db.executemany("INSERT INTO dead VALUES(?)", [("A",), ("B",), ("C",)])
        db.commit()
        redrive(db, True)
        redrive(db, False)
        effects = [r[0] for r in db.execute("SELECT operation FROM effect ORDER BY operation")]
        return effects, db.execute("SELECT COUNT(*) FROM dead").fetchone()[0]


def riskiest_cohort(guard):
    uploads = {"A": (90, 9800), "B": (10, 200)}

    def score(cohort):
        failed, eligible = uploads[cohort]
        return failed / eligible if guard else failed

    first, second = sorted(uploads, key=score, reverse=True)
    return first, round(score(first) / score(second), 1)


def interrupted_handoff(guard):
    def effects_after(interrupted):
        outbox, broker, effects = ["op-1"], [], []

        def hand_over(source, target, keep_until_stored, interrupt):
            for operation in list(source):
                if not keep_until_stored:
                    source.remove(operation)
                    if interrupt:
                        return
                if operation not in target:
                    target.append(operation)
                if keep_until_stored:
                    if interrupt:
                        return
                    source.remove(operation)

        for attempt in ("first", "resumed"):
            hand_over(outbox, broker, True, (attempt, interrupted) == ("first", "publish"))
            hand_over(broker, effects, guard, (attempt, interrupted) == ("first", "consume"))
        return effects

    return effects_after("publish"), effects_after("consume")


def full_outbox(guard):
    capacity, alert_at, refuse_at = 100, 60, 80
    published, pending, signals = 50, 0, []
    while True:
        stored = published + pending
        watched = stored if guard else pending
        if stored == capacity:
            return signals + ["database full"]
        if watched == refuse_at:
            return signals + ["intake refused"]
        if watched == alert_at:
            signals.append("alert")
        pending += 1


def hung_handler(guard):
    lease_length, hold_limit = 30, 60

    def outcome(finishes_at):
        expires = lease_length
        for now in range(10, 600, 10):
            if now == finishes_at:
                return "finished"
            if now >= expires:
                return f"released at {now}"
            if not guard or now + lease_length <= hold_limit:
                expires = now + lease_length
        return "still held"

    return outcome(None), outcome(50)


def rolling_limit(guard):
    limit, window, arrivals = 60, 60, 100
    tokens, admitted = limit, []
    for second in range(30, 121):
        if guard:
            recent = [at for at in admitted if second - at < window]
            allowed = limit - len(recent)
        else:
            allowed = tokens
        taken = min(arrivals, allowed)
        tokens = min(limit, tokens - taken + 1)
        admitted.extend([second] * taken)
    worst_window = max(sum(start <= at < start + window for at in admitted) for start in admitted)
    return worst_window, len(admitted)


def slot_after_timeout(guard):
    slots, caller_timeout, stall_ends = 2, 2, 6
    running, started, peak = [], 0, 0
    for now in range(10):
        if now == stall_ends:
            running.clear()
        holders = running if guard else [start for start in running if now - start < caller_timeout]
        if len(holders) < slots:
            running.append(now)
            started += 1
        peak = max(peak, len(running))
    return peak, started


def stalled_sink(guard):
    queue_limit, sender_limit = 10, 5
    queue, blocked, held = [], [], []
    for arrival in range(1, 101):
        if len(queue) < queue_limit:
            queue.append(arrival)
        elif not guard or len(blocked) < sender_limit:
            blocked.append(arrival)
        if arrival in (50, 100):
            held.append(len(queue) + len(blocked))
    while queue:
        queue.pop(0)
        if blocked:
            queue.append(blocked.pop(0))
    return held + [len(queue) + len(blocked)]


def shed_before_acceptance(guard):
    with closing(connect(":memory:")) as db:
        db.execute("CREATE TABLE job(id TEXT PRIMARY KEY, state TEXT)")

        def submit(job, crash_before_reply):
            waiting = db.execute("SELECT COUNT(*) FROM job WHERE state='accepted'").fetchone()[0]
            full = waiting >= 1
            if full and guard:
                return 503
            with db:
                db.execute("INSERT INTO job VALUES(?, 'accepted')", (job,))
            if crash_before_reply:
                raise ConnectionError
            return 503 if full else 202

        try:
            submit("payment", True)
        except ConnectionError:
            pass
        reply = submit("report", False)
        with db:
            db.execute("UPDATE job SET state='finished' WHERE state='accepted'")
        return reply, list(db.execute("SELECT id, state FROM job ORDER BY id"))


def main():
    cases = [
        ("P14", page, [1, 5, 8, 9, 12]),
        ("D29", membership, [("A", "editor"), ("B", "viewer")]),
        ("L01", lease, "B"),
        ("X02", scan, [True, False]),
        ("L06", ledger, False),
        ("E01", loading, (True, False, "B")),
        ("B01", replay, ["A", "B", "C"]),
        ("P16", lambda guard: poll(guard, True), [102, 101, 103]),
        ("P16", lambda guard: poll(True, guard), [102, 101, 103]),
        ("S10", booking, [(42, 600), (42, 660), (43, 630)]),
        ("S11", invalidate, "v8"),
        ("L10", reclaim, ([0, 1], "attempt 3")),
        ("T07", failed_parallel_call, []),
        ("T08", singleflight_cancel, ("cancelled", "v1", True)),
        ("S03", singleflight_cleanup, ["error", "v1"]),
        ("S13", shared_mutation, ["viewer"]),
        ("C37", fenced_lease_fill, "v8"),
        ("S14", waiter_fallthrough, (1, 4)),
        ("S15", lease_livelock, ("v8", 1, 0)),
        ("S16", replica_repoison, "v8"),
        ("S17", lambda guard: negative_cache("penetration", guard), (1, None)),
        ("S17", lambda guard: negative_cache("create", guard), "v1"),
        ("S19", eviction_isolation, (True, 0)),
        ("C40", scaling_ladder, (0, 8000)),
        ("S22", sync_quorum, [True, False]),
        ("S23", monotonic_reads, [2, 3, 3]),
        ("S24", failover_id_reuse, "bob-receipt"),
        ("S25", split_brain_fence, ["new-primary"]),
        ("S26", celebrity_shard, 50),
        ("S27", cross_shard_lookup, (True, True)),
        ("S28", rebalance_movement, True),
        ("S01", silent_zero_row_update, (20, 0)),
        ("S08", cross_shard_cdc_read_model, (6, 5)),
        ("S29", saturated_migration_catchup, True),
        ("S30", cross_shard_pending_ledger, (60, 40)),
        ("S31", regional_write_authority, 1),
        ("N02", riskiest_cohort, ("B", 5.4)),
        ("N03", hidden_serializer_calls, [(2, True), (2, True)]),
        ("N07", unmeasured_gap, (
            {"upstream connect": 3, "unexplained": 1997},
            {"upstream connect": 3, "database": 1900, "unexplained": 97},
        )),
        ("N08", last_permit, (1, 100)),
        ("N10", reopen_dependency, ([1, 1, 2, 1, 2, 3], 0)),
        ("L02", crash_around_ack, [10, 10]),
        ("L07", replay_after_key_expiry, (1, 1)),
        ("L12", stuck_event, (True, False)),
        ("L13", stopped_consumer, (["email"], [])),
        ("L16", redrive_after_crash, (["A", "B", "C"], 0)),
        ("G34", interrupted_handoff, (["op-1"], ["op-1"])),
        ("L14", full_outbox, ["alert", "intake refused"]),
        ("L15", hung_handler, ("released at 60", "finished")),
        ("N11", rolling_limit, (60, 120)),
        ("N12", slot_after_timeout, (2, 4)),
        ("N13", stalled_sink, [15, 15, 0]),
        ("N14", shed_before_acceptance, (503, [("payment", "finished")])),
    ]
    for key, run, expected in cases:
        flawed, fixed = run(False), run(True)
        if flawed == expected or fixed != expected:
            raise AssertionError((key, flawed, fixed, expected))
        print(f"{key}  rejected {flawed!r}  accepted {fixed!r}")


if __name__ == "__main__":
    main()
