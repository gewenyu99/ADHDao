# Shared state · Cases

[Short checks](shared-state.md) · [Playbook](shared-state-playbook.md)

- [S01–S02 · Scarce resources](#s01)
- [S03–S05 · Cache survival](#s03)
- [S06–S08 · Placement and lag](#s06)
- [S09 · Check session affinity](#s09)
- [S10 · Overlapping ranges](#s10)
- [S11–S12 · Invalidate after a write](#s11)
- [S13–S16 · Coordinate cache fills](#s13)
- [S17–S20 · Protect cache tiers](#s17)
- [S21 · Shape cache keys](#s21)
- [S22–S25 · Replicate and fail over](#s22)
- [S26–S30 · Shard horizontally](#s26)
- [S31 · Distribute across regions](#s31)

## S01

**Race for the last unit.** A conditional debit (`UPDATE accounts SET credits = credits - $1 WHERE id = $2 AND credits >= $1`) affecting zero rows still returns without throwing an exception. If the handler skips checking `rowCount === 1` (or `RETURNING`) and proceeds to reserve stock or credit a second shard, source stock looks valid while callers receive double tickets or minted credits.

**Verification.** Force both decisions from the same starting balance. Assert the handler checks affected rows (`rowCount === 1` or non-empty `RETURNING`) and aborts on zero matched rows rather than assuming an exception. Check both responses and a fresh read of owners. Abort between debit and ownership. Require both writes or neither (or a pending-ledger transfer — [S30](#s30)). Retry after a lost reply under the original ID.

## S02

**Exhaust a shared limit.** Uniqueness per person allows eleven distinct memberships. A retry that reuses an earlier count can violate the same rule after a serialization failure.

**Verification.** Pause both before admission. Release together, retry any aborted transaction from a fresh read and check the committed count. Race an independent team as a control. Compare wait time with the cost of retrying the decision.

## S03

**Fail a shared fill.** Caching the failed promise in an in-process `singleflight` `inFlight` map turns one transient error into a permanent outage for every subsequent caller. Immediately retrying each waiter can overwhelm a recovering origin.

**Verification.** Block one fetch, attach three clients and cancel one (including testing caller 1’s abort signal so initiator cancellation cannot fail healthy waiters — [T08](tests-guide.md#t08)). Reject the fetch, and separately throw synchronously before a promise settles. Verify mandatory `finally` cleanup removes the `inFlight` entry, waiters complete within their deadlines, and the next caller triggers one clean fresh attempt. Probe an unrelated key during the stall. Let an old fill fail after a newer one starts. Its cleanup must remove only its own entry.

## S04

**Test stale cutoffs.** Freshness is a property of each business invariant, not the database table or JSON blob that happens to bundle fields together. One value can be safe for a display name or logo and unsafe for an access decision such as a revoked admin or SSO kill-switch. Sliding expiration on every hit can serve stale data forever.

**Verification.** Split security and revocation fields out of long-TTL display blobs into separate keys (or bypass the cache). Use a clock and a versioned fixture. Compare soft expiry, hard expiry and revocation while reads continue. Verify each fallback, upper bound on origin work and recovery to the newest value when refresh resumes ([C35](capacity-guide.md#c35), [D19](relational-design-guide.md#d19)).

## S05

**Measure concurrent misses.** At 2,000 requests/s and a 100 ms fill, about 200 requests arrive during one fill. Local `singleflight` coalescing still produces one origin call per server (four across four workers). Staggering expiry helps distinct keys more than one viral key.

**Verification.** Measure conditional miss rates at each layer. Compare cold start, mass expiry, eviction and outage. Count simultaneous origin calls, bounded waiters and unrelated-key latency. Add cross-server Redis filling leases only if the remaining per-server burst exceeds origin headroom, then verify waiters fail fast ([S14](#s14)) and single hot keys do not saturate one cache shard ([S18](#s18)).

## S06

**Read during lag.** A writer can see its own edit through affinity while a different reader sees stale data. A fixed sleep can pass without exercising either path. When a miss rebuilds a shared cache from a lagging replica, brief replication lag can also turn into a full-TTL poisoned cache entry ([S16](#s16)).

**Verification.** Capture post-commit LSN/version, replica replay position, cached version and destination. Force a post-write read onto a lagging replica whose lag exceeds any fixed write-sticky timer. Compare a heuristic write-sticky primary routing window against causal LSN tracking (recording primary `pg_current_wal_lsn()` immediately after `COMMIT` — never pre-commit — and routing reads only to standbys where `pg_is_in_recovery()` holds and `pg_last_wal_replay_lsn() >= commit_lsn`, falling back to the primary or a bounded wait — see also [S23](#s23) for non-writing readers). Repeat for revocation and for an allowed stale counter.

To tell whether a copy is current, compare its version with the authoritative row for the same object, read from the authority itself. Two lagging copies can agree and both be old. Equal versions prove agreement only if every relevant change raises the version and the copy stores its data and version together. The version returned to a writer is a minimum for that writer’s later reads. It cannot reveal a newer change by someone else.

Pin the copy at 8 and advance the source to 9. Comparing with a reader still at 8 must not count as proof. Comparing with the source must show the gap. After replay, read through a snapshot opened earlier and through a fresh one. The older snapshot can still return 8.

## S07

**Split a partition.** Changing a modulus can send the same key to a different owner while old clients still write the original shard. One hot indivisible record may gain no throughput.

**Verification.** Trace old and new lookups during copy, switch and rollback. Pause the copy, edit the source, retry using both maps and compare versions after repair. Measure relieved writes against read fan-out and ordering costs. Under one map version, send edge-case keys through every router, worker and script. Each must choose the same shard.

## S08

**Merge a global page.** Sharding optimizes for one access pattern; broadcasting a global filtered or sorted query across `N` shards amplifies tail latency (`1 - (1 - p)^N` — at `N = 64` shards and `p = 0.01`, `47.4%` of requests hit P99 tail latency, [C08](capacity-guide.md#c08)) and turns `OFFSET` pagination into `O(N × (offset + limit))` fetched rows before merging and discarding. Duplicates, permission filtering and a missing shard can also leave an incomplete top ten even when more rows exist.

**Verification.** Compare pages against a single sorted authorized fixture. Require a unique tie-breaker, bounded refill and stable continuation, and measure `O(N × (offset + limit))` scan and tail amplification as shard count grows. For global filtered or paginated views across many shards, project changes via outbox/WAL CDC into a dedicated read model or OLAP/search store with explicit bounded staleness ([C29](capacity-guide.md#c29), [S27](#s27)). Test a missing shard and either expose incompleteness or fail according to the contract. For aggregates, compare the merged partials with one pass over all rows, including averages and distinct counts.

## S09

**Switch pool connections.** A setup statement and its dependent query may execute on different backends. Another borrower can inherit settings that the first caller assumed were private.

**Verification.** Use isolated fixtures for a session setting, temporary table and session lock where supported. Log backend labels across boundaries. Check visibility and cleanup on rollback, cancellation and reuse. Compare a pinned session with transaction-scoped alternatives.

## S10

**Race overlapping bookings.** Both requests find the room free, then insert different start times. A unique key on room and start accepts both.

**Verification.** Start both writers together from independent connections. Where the check is unguarded, hold both after it. With a room lock, hold the first after its insert and confirm the second waits, then rechecks. Require one booking and one clear conflict. Use half-open ranges so adjacent bookings pass. Try a cancelled booking, an empty range and a writer that bypasses the service.

Let the database reject the overlap where it can. PostgreSQL offers exclusion constraints. Check the syntax for the deployed version, and map only that violation to an unavailable room. Otherwise lock the room row ([G12](guarantees-guide.md#g12)) and check in a later statement at Read Committed. At Repeatable Read the waiting writer keeps its old snapshot and can double-book.

## S11

**Refill before commit.** Deleting the cached value first looks safe because a failed update costs only one extra read. When the update succeeds, a reader arriving before commit reloads the old value, and nothing deletes it again. A busy key makes this likely.

**Verification.** Pause between the delete and the commit, read once, then commit. Compare the cache with the source. Move the invalidation after commit — deleting both `{key}` and `{key}:lease` atomically — and repeat.

Three races remain after that move. A slow reader can store an old value ([C37](capacity-guide.md#c37)). A miss after invalidation can refill from a lagging replica and re-poison the cache for the full TTL ([S16](#s16), [S06](#s06)). If writers replace the value instead of deleting it, commit A then B, store B then A, and check that the older value loses ([G20](guarantees-guide.md#g20)).

## S12

**Bound a lost invalidation.** A process that dies between the commit and the cache delete leaves a correct row and an old cached copy. The caller may see a timeout, but nothing records the missed delete.

**Verification.** Set a staleness limit per field. Kill the writer after commit, then separately make the delete fail. Time how long readers see the old value while reads continue. Test a revoked permission separately from a display name.

Combine a fast best-effort post-commit `DEL {key} {key}:lease` with durable recovery via a transactional outbox ([L04](delivery-guide.md#l04), [G15](guarantees-guide.md#g15)) or WAL-driven CDC and an idempotent at-least-once relay (also deleting both value and lease). Neither removes the asynchronous propagation window or bounds delay when the relay is down; only a non-sliding TTL that reads cannot extend, or an authoritative check against the source, enforces the field’s hard staleness limit.

## S13

**Isolate shared values.** Returning the same mutable object reference from an in-process `singleflight` fetch or L1 cache lets one caller’s in-place edit corrupt every coalesced waiter and every later cache hit.

**Verification.** Coalesce two callers on one miss, and separately serve two sequential hits from an L1 cache. Have the first caller mutate a nested field or array on the returned value. Verify the second caller and a subsequent read still observe the unmodified value by freezing immutable payloads or returning a defensive clone/re-parse per caller.

## S14

**Fail fast on lease wait.** Even with a valid distributed filling lease (`SET {key}:lease <token> NX PX <ttl>`), a slow origin rebuild (`wait_deadline < origin_latency < lease_ttl`) causes waiting callers to hit their wait deadline. If timed-out waiters fall through directly to the origin, one brief slowdown becomes an N-way stampede.

**Verification.** Claim `{key}:lease` with holder A and stall the origin past waiter B’s deadline while keeping the lease valid. Attach concurrent waiters using jittered backoff and a strict wait budget. Require zero extra origin queries from timed-out waiters — they must return 503 or bounded non-security stale data — and verify a control where holder A finishes before the wait deadline lets waiters succeed without extra origin calls ([C37](capacity-guide.md#c37)).

## S15

**Prevent lease livelock.** When origin rebuild latency exceeds the filling-lease TTL (`origin_latency > lease_ttl`), holder A finishes after its lease expires, fails the atomic Lua fencing check, and leaves Redis empty while holder B starts a new takeover query that also expires. Fencing preserves safety while trapping the cache at 0% fill rate under continuous origin load.

**Verification.** Delay origin rebuild beyond `lease_ttl` under steady reads. Observe repeated fenced rejections, an empty cache and ongoing takeover queries. Fix by sizing `lease_ttl` with headroom above P99 rebuild latency, setting `db_query_timeout` strictly below `lease_ttl`, never populating L1 on a rejected fill, and alerting on `cache_lease_expired_before_fill` (measured locally via monotonic `elapsed_ms >= lease_ttl_ms` when fenced publish returns `0`). Keep cache filling leases short without heartbeats; use fenced heartbeats only for long-running background jobs ([L01](delivery-guide.md#l01), [L10](delivery-guide.md#l10)).

## S16

**Guard replica refills.** Moving invalidation after commit ([S11](#s11)) and adding a fenced filling lease ([C37](capacity-guide.md#c37)) still fails if a cache miss rebuilds from a lagging read replica. The refill starts after both the commit and the delete, holds a valid lease, reads pre-update data from the replica, and caches the stale value for the full TTL — turning 50 ms of replication lag into an hour of stale reads even after the replica catches up.

**Verification.** Commit v8 on the primary, atomically delete `{key}` and `{key}:lease`, hold the read replica at v7, trigger a cache miss under a fresh lease, then advance the replica to v8. Confirm subsequent reads do not remain stuck on v7. Fix by rebuilding cache misses from the primary or verifying the replica has reached the required LSN/version before storing the value ([G20](guarantees-guide.md#g20)).

## S17

**Block missing-key floods.** High-QPS lookups for nonexistent keys suffer a 0% cache hit rate because `NOT FOUND` is never stored, letting bots, deleted tenants or bad IDs hammer the origin directly (cache penetration). When an attacker floods distinct random valid-format IDs, caching negative sentinels alone still suffers a 0% hit rate and bloats cache memory, evicting real hot keys. Conversely, caching a negative sentinel without deleting it on creation keeps newly created records returning 404 until the sentinel expires.

**Verification.** Replay both repeated missing-key lookups and a high-cardinality flood of malformed and distinct random valid-format nonexistent keys. Confirm input validation rejects malformed keys before cache or origin, tiered per-caller `404`/miss-budget rate limiting caps random-ID probes separately from normal `200` traffic, and a distinct short-TTL negative sentinel (or a synchronized Bloom filter for bounded catalogs — noting standard Bloom filters use fixed memory per key with zero false negatives only if updated on every create plus outbox/CDC replay, and require periodic rebuilds rather than non-idempotent delete decrements) plus a rebuild bulkhead caps origin lookups without bloating cache memory. Then create one negatively cached or pre-filter-absent key — and separately race creation against an in-flight `NOT FOUND` fill — verifying the writer updates any filter and invalidates `{key}` and `{key}:lease` so the new record becomes visible immediately and the stale negative fill is fenced out.

## S18

**Relieve a hot cache key.** Even at a 100% cache hit rate and a healthy database, a single Redis key hashes to one shard and executes on one single-threaded command loop. Adding Redis shards leaves that shard pinned at 100% CPU while cluster-average utilization looks comfortable (compare write-partition hotspots in [G31](guarantees-guide.md#g31) and partition splitting in [S07](#s07)).

**Verification.** Compare single-key peak QPS and payload transfer rate against one Redis shard’s command and network ceiling rather than the cluster total. Add a Redis shard and confirm hot-key latency does not drop. Relieve the hot key with a bounded short-TTL in-process L1 cache (1–5 s, respecting the field’s staleness bound and [S13](#s13) value isolation) or replicated hot keys `{key#0}..{key#k}` (placing the replica index inside the hash tag so replicas spread across slots/shards while each `{key#i}` and `{key#i}:lease` stays co-located, invalidated via per-replica fan-out `DEL` — never `{key}#0..k`, which collapses all replicas onto one shard).

## S19

**Isolate eviction domains.** Putting disposable LRU cache entries and stateful keys (sessions, distributed job locks, rate-limit buckets, deduplication keys) on one `allkeys-lru` or `volatile-*` Redis lets memory pressure silently drop active sessions, reset quotas or evict live leases. Switching a shared Redis to `volatile-lru`, `volatile-lfu` or `volatile-ttl` still fails because sessions, rate-limit windows, deduplication receipts and filling leases all carry `EX`/`PX` TTLs of their own to avoid leaking memory, making them eligible eviction victims alongside disposable cache entries. When a filling lease is evicted under approximated LRU (`maxmemory-samples`), atomic Lua fencing still fails closed against stale writes, yet stampede protection breaks and triggers fenced-rejection churn.

**Verification.** Fill disposable cache space to `maxmemory` while active sessions, rate limits and leases are live. Require zero evictions (`evicted_keys = 0`) on stateful data. Run stateful Redis separately under `maxmemory-policy noeviction` with bounded TTLs and alert on `used_memory / maxmemory` headroom and `OOM` write rejections. On fenced cache pools, isolate large disposable blobs and alert on eviction-rate spikes alongside fenced rejections and hit-rate drops rather than raw `evicted_keys > 0`.

## S20

**Resist scan eviction.** Even when stateful keys live on a separate `noeviction` store ([S19](#s19)), a disposable `allkeys-lru` cache promotes every newly read key to the head of a single recency list — the same scan-pollution flaw that motivated multi-queue/midpoint-insertion OS page caches and database buffer pools. One nightly batch job, scraper sweep, export scan or high-cardinality negative-cache burst touching cold keys once can flush the entire hot working set, collapsing hit rate toward 0% and spiking origin load.

**Verification.** Hold a hot working set under steady reads, then stream a one-off cold-key scan exceeding `maxmemory` and measure hot-key retention and post-scan hit rate. Switch scan-exposed disposable caches from `allkeys-lru` to frequency-aware `allkeys-lfu` (with headroom and decay tuned for working-set turnover) and bypass the cache entirely on bulk exports or batch scans so cold scans cause zero working-set evictions.

## S21

**Bound invalidation fan-out.** Denormalizing a shared role or org setting into `N` per-user cache blobs (`user:<id>:effective_perms`) turns one shared edit into an `O(N)` delete storm that spikes cache and relay load and leaves half the tenant stale if the invalidator crashes mid-fan-out (compare database rename fan-out in [D22](relational-design-guide.md#d22)).

**Verification.** Edit a shared entity referenced by many users and abort midway through a denormalized fan-out delete. Compare against two `O(1)`-write alternatives and measure post-edit origin misses: (1) normalize cache keys along mutation boundaries (`user:<id>:roles` separate from `role:<id>:perms`) so a role edit deletes one key and triggers at most one shared origin rebuild (trading fan-out writes for a hot shared key protected by `singleflight`, a fenced lease and optional tiny L1 — [S05](#s05), [S18](#s18)) at the cost of an extra read hop (pipelined per-role `GET`s or L1 lookup); or (2) version derived keys with a monotonic epoch (`user:<id>:perms:e<epoch>`) backed by a durable or `noeviction` epoch counter (`role:<id>:epoch`), noting that an `O(1)` epoch bump still triggers `O(N)` per-user cache misses on next read plus orphaned prior-epoch keys, and verifying cache eviction cannot drop the epoch and resurrect stale entries ([S19](#s19), [G18](guarantees-guide.md#g18)).

## S22

**Stall a sync replica.** Requiring synchronous commit across every replica gives zero committed data loss (`RPO = 0`) at the price of worse write availability than a single machine: any one standby restart, deploy or network hiccup blocks 100% of primary commits. Conversely, pure asynchronous replication keeps primary commits fast while losing acknowledged writes if the primary fails before shipping WAL, and standard WAL-flush acknowledgement (`synchronous_commit = on`) guarantees standby durability without yet replaying rows for immediate standby reads (`remote_apply`).

**Verification.** Run primary writes against at least two standbys, then freeze or disconnect one standby. Verify full-sync mode blocks commits while quorum semi-synchronous replication (for example, PostgreSQL `synchronous_standby_names = 'ANY 1 (s1, s2)'`) continues acknowledging durable commits via the healthy standby with zero silent downgrade to async. Separately test immediate standby read visibility when transactions use `on` versus `remote_apply`.

## S23

**Enforce monotonic reads.** Even when write-sticky routing protects a writer’s own follow-up read ([S06](#s06)), a user who performs zero writes can observe time going backward when load balancing sends request 1 to caught-up replica A (`LSN 500`, showing a colleague’s new comment) and request 2 to lagging replica B (`LSN 450`, where that comment disappears).

**Verification.** Hold replica A at `LSN 500` and replica B at `LSN 450`, then issue consecutive reads for a non-writing session across the pool. Confirm round-robin routing regresses from `500` to `450`, while session-pinned replica routing (consistent-hashing `session_id` to one replica) paired with a session high-water `last_seen_lsn` check on replica failover (`pg_last_wal_replay_lsn() >= last_seen_lsn`, falling back to primary) never returns an older state even after killing replica A.

## S24

**Prevent failover ID reuse.** When a primary commits under asynchronous replication, emits external side effects (charging a payment provider, sending an email, populating Redis `order:1001` for tenant A) and crashes before shipping its final WAL bytes, promoting the lagging standby loses those rows and rolls local auto-increment sequences backward. The new primary then assigns `order_id = 1001` to tenant B — leaking tenant A’s cached payload or colliding with external provider idempotency records ([X07](access-guide.md#x07), [G15](guarantees-guide.md#g15)).

**Verification.** Commit rows `1001..1003` on the primary, populate external cache and provider receipts keyed by those IDs, drop the unreplicated WAL and promote the lagging standby. Insert a new row for another tenant on the promoted primary. Confirm non-recyclable external identifiers (UUIDv7, UUIDv4, ULID or shard/epoch-prefixed IDs) prevent ID collisions, quorum semi-sync ([S22](#s22)) or provider reconciliation ([L06](delivery-guide.md#l06)) bounds lost commits before irreversible sends, orphaned commits on the old primary’s diverged WAL timeline are audited before `pg_rewind` rejoin, and cache entries referencing lost LSNs cannot leak across tenants.

## S25

**Fence a deposed primary.** During an asymmetric network partition, storage stall or long VM pause, a failover controller can promote a standby while the old primary remains alive and continues accepting writes over existing pooled connections — creating two diverging split-brain primaries that violate uniqueness, double-spend balances and corrupt replication timelines (contrast planned multi-writer arbitration in [G21](guarantees-guide.md#g21) and [E09](review-evidence-guide.md#e09)).

**Verification.** Partition the primary from the consensus store while keeping a writer connected directly to the old primary, then trigger failover. Confirm a standby cannot promote until the primary’s consensus leader lease (`etcd`/`Consul`/Raft TTL) expires, and that the deposed primary self-fences to read-only/shutdown and terminates open write connections (backed by a watchdog or fence expiring strictly before the consensus lease TTL — using a host-clock hardware watchdog or external STONITH/storage fence where hypervisor VM pauses can freeze guest kernel timers) so zero conflicting writes commit on the old primary after promotion.

## S26

**Choose a shard key.** Sharding by sequential ID or `created_at` range funnels 100% of new writes onto the latest shard, while hashing fine-grained entity IDs (`hash(user_id)`) scatters a single organization’s rows across shards — turning local joins, foreign keys and single-tenant ACID transactions into distributed queries. Sharding multi-tenant schemas by `org_id` keeps single-tenant joins and ACID local, until one celebrity enterprise tenant pins its shared physical shard and starves small co-located neighbors ([C19](capacity-guide.md#c19), [D23](relational-design-guide.md#d23)).

**Verification.** Only evaluate horizontal sharding after exhausting [C40](capacity-guide.md#c40)’s single-node and functional-partitioning rungs. Compare candidate shard keys on tenant-scoped transactions, write distribution and cross-shard fan-out. Inject one celebrity tenant at 100× median write/read load alongside quiet neighbors on the same shard; verify routing-directory isolation onto a dedicated physical shard (plus composite `(org_id, bucket)` sub-sharding strictly for massive append-only child tables) restores neighbor SLOs without breaking normal tenants’ local ACID.

## S27

**Route a cross-shard lookup.** When tables are sharded by `org_id`, authenticating by `email`, resolving an opaque invite token or handling an external `webhook_id` lacks the shard key. Broadcasting a scatter-gather query to all `M` shards multiplies load `M`-fold, inflates tail latency to the slowest shard (`1 - (1 - p)^M` — [C08](capacity-guide.md#c08)), turns any single shard outage into a cluster-wide failure, and still cannot enforce global `UNIQUE (email)` across shards.

**Verification.** Fail one of `M` shards during a secondary-key lookup, and separately race concurrent registrations of the same `email` targeted at two different `org_id` shards. Replace scatter-gather by encoding the logical shard ID inside system-minted tokens/IDs where possible, and by routing natural secondary keys (`email -> home_shard / org_id`) through a cached global lookup directory table that enforces global uniqueness in one authoritative store and reconciles crash-interrupted creates via outbox/sweeps ([G32](guarantees-guide.md#g32), [D26](relational-design-guide.md#d26)).

## S28

**Bound rebalance movement.** Routing keys via `hash(key) % N` remaps `N / (N + 1)` of all keys when adding one shard (`4 / 5 = 80%` moved on a `4 -> 5` resize, versus the `1 / 5 = 20%` ideal), triggering catastrophic cache misses or multi-terabyte re-bucketing. Raw consistent hashing with one token per node bounds movement to `~1 / (N + 1)` while suffering severe per-shard load skew, and splitting arbitrary hash ranges inside live relational B-trees causes heavy table scans and dead-tuple bloat.

**Verification.** Resize a four-node routing map to five nodes over a uniform key corpus and measure both moved-key fraction and max-to-mean shard skew. Confirm `hash(key) % N` moves ~80% of keys, consistent hashing with `100–256` virtual nodes per host bounds cache/KV movement near 20% with low variance, and relational databases using fixed logical shards (`L = 1,024+` logical schemas/vshards or `16,384` slots mapped to physical hosts in a routing directory) move `~1 / 5` of logical shards cleanly via logical replication and fenced per-shard cutover ([S07](#s07)).

## S29

**Catch up live migrations.** Starting logical replication or a dual-write backfill on a primary already running near write saturation cannot converge when `inflow >= replay`: the target never drains its lag ([C17](capacity-guide.md#c17)), replication slots retain unbounded WAL until primary disk fills — or `max_slot_wal_keep_size` invalidates the slot mid-copy and forces a restart — and extra read I/O pushes production traffic over the edge.

**Verification.** Measure live primary write rate against realistic target replay rate before opening a migration slot, and simulate `inflow >= replay` alongside `max_slot_wal_keep_size` bounds. When positive catch-up margin does not exist on a saturated primary, select and rehearse an explicit strategy: (1) physical replica split (clone/promote physical replicas, flip routing and lazily delete the unused half), (2) slice-by-slice logical-shard copies reading initial snapshots from a read replica, (3) over-provisioned targets with secondary indexes dropped during copy plus off-peak cutover, (4) a planned short read-only maintenance window that drops inflow to zero, or (5) cut-forward routing placing new tenants on new shards first ([G24](guarantees-guide.md#g24), [S07](#s07)).

## S30

**Settle cross-shard transfers.** Holding cross-shard `SELECT ... FOR UPDATE` locks across network calls stalls both shards whenever a coordinator crashes or slows down. Replacing locks with non-blocking pending ledger holds still fails if the debit ignores a silent zero-row conditional `UPDATE` ([S01](#s01)), if a stale abort worker bypasses coordinator mutual exclusion and refunds a committed transfer, or if recovery undoes a transfer after the coordinator already committed.

**Verification.** Model one authoritative coordinator record (`transfers`), a non-blocking pending ledger hold on the source shard, and an idempotent credit record keyed by `transfer_id` on the destination shard. Enforce mutual exclusion at the coordinator first (`UPDATE transfers SET status = 'aborted' WHERE transfer_id = $1 AND status = 'pending'` checking `rowCount === 1`, symmetrically with `pending -> committed`) before any abort worker may touch the source shard. Crash before `committed` and verify recovery aborts at the coordinator and releases the source hold once via conditional atomic finalization (`WHERE transfer_id = $1 AND status = 'pending' RETURNING amount`). Crash after `committed`, pause a stale pre-commit abort worker across the commit point, and verify coordinator CAS rejects the abort while recovery rolls forward idempotently — settling the source hold (refusing to credit destination if the hold is `aborted`) and crediting destination once with exact balance conservation ([G32](guarantees-guide.md#g32)).

## S31

**Pin regional write authority.** Speed-of-light cross-region latency (~70–100 ms RTT between US and EU) and PACELC make 5 ms local writes in two regions and strong global consistency on shared mutable invariants (`seats_remaining`, `UNIQUE (email)`, balances) physically impossible: either every write pays cross-region consensus RTT or concurrent regional writes oversell and duplicate. Conversely, immutable append-only logs (`audit_events` keyed by UUIDv4/UUIDv7) carry no cross-region mutable conflict and can safely write locally and replicate asynchronously.

**Verification.** Race two distant regions claiming the last tenant seat and registering the same email while cross-region replication lags. Confirm active-active local writes violate both invariants while append-only UUID logs merge losslessly without conflicts. For multi-region B2B SaaS, pin each organization (`org_id`) to one authoritative home regional cell via a lightweight global routing directory, verifying local 5 ms ACID writes, enforced data residency and regional blast-radius isolation ([G21](guarantees-guide.md#g21), [S26](#s26)).
