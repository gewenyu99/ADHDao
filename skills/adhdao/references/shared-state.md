# Shared state

Open an ID for the case and verification steps.

## Scarce resources

Use when a write consumes capacity or enforces a limit across rows. Skip independent records with no shared bound.

**Trade-off.** A conditional write is cheap for a single counter. Wider rules may require coordination and retries.

- [ ] [S01 · Race for the last unit](shared-state-guide.md#s01) — Start at one. Race two requests. One owns the unit, one loses and stock ends at zero.
- [ ] [S02 · Exhaust a shared limit](shared-state-guide.md#s02) — Let two writers each observe nine of ten places. Their different row keys must still respect ten.

## Cache survival

Use when a key can be shared, refilled or served stale. Skip uncached single-source reads.

**Trade-off.** A stale fallback reduces load but needs a hard age limit for each decision.

- [ ] [S03 · Fail a shared fill](shared-state-guide.md#s03) — Reject a shared fetch. Release every waiter. The next caller must be able to fetch again.
- [ ] [S04 · Test stale cutoffs](shared-state-guide.md#s04) — Fail refresh just before and at hard expiry. Verify the display and permission paths independently.
- [ ] [S05 · Measure concurrent misses](shared-state-guide.md#s05) — Expire one hot key on four workers. Count origin calls per worker and across all four.

## Placement and lag

Use when copies, routing maps or partition boundaries change. Skip a single authoritative copy without repartitioning.

**Trade-off.** Splitting a key can reduce write contention while multiplying read work and migration risk.

- [ ] [S06 · Read during lag](shared-state-guide.md#s06) — Delay replication after commit. Check the writer’s next read and an independent reader separately. Compare versions with the source, not with another replica.
- [ ] [S07 · Split a partition](shared-state-guide.md#s07) — Retry a pre-split write through an old map during cutover. Locate one authoritative outcome.
- [ ] [S08 · Merge a global page](shared-state-guide.md#s08) — Tie scores across shards, duplicate a migrating item and withhold one shard. Never label an incomplete top ten final.

## Check session affinity

Use when a pool changes which server executes consecutive statements. Skip stateless calls with no session dependence.

**Trade-off.** Pinning a connection preserves local state at the cost of lower reuse.

- [ ] [S09 · Switch pool connections](shared-state-guide.md#s09) — Interleave two clients over two backends. Session state must follow the promised owner or be rejected.

## Overlapping ranges

Use when two rows conflict because their times or ranges overlap. Skip conflicts an equal key already expresses.

**Trade-off.** A range constraint covers every writer. A parent lock is easier to read but binds only the writers that take it.

- [ ] [S10 · Race overlapping bookings](shared-state-guide.md#s10) — Start with an empty room. Race 10:00–11:00 against 10:30–11:30. One wins. A booking at 11:00 and one in another room both succeed.

## Invalidate after a write

Use when a write deletes or replaces a cached copy held in another store. Skip caches updated in the same transaction as their source.

**Trade-off.** Deleting after commit leaves a short stale window. Closing the crash gap costs a durable record and a relay.

- [ ] [S11 · Refill before commit](shared-state-guide.md#s11) — Pause the writer between invalidation and commit. Let a reader miss and refill. After commit the old value must not survive.
- [ ] [S12 · Bound a lost invalidation](shared-state-guide.md#s12) — Kill the writer after commit and before the cache delete. The old value must be gone within that field’s limit, even with the relay down.

## Coordinate cache fills

Use when callers share in-process fills, hold distributed fill leases or rebuild caches from replicas. Skip direct uncached reads.

**Trade-off.** Fenced leases and primary rebuilds stop stampedes and stale poison at the cost of extra hops and fast failures during overload.

- [ ] [S13 · Isolate shared values](shared-state-guide.md#s13) — Mutate the object returned to one coalesced or local-cache caller. Concurrent waiters and later hits must still see the clean value.
- [ ] [S14 · Fail fast on lease wait](shared-state-guide.md#s14) — Hold a filling lease past a waiter’s deadline. Waiters must shed load or serve bounded non-security stale data instead of querying the origin.
- [ ] [S15 · Prevent lease livelock](shared-state-guide.md#s15) — Make origin rebuild slower than the filling-lease TTL. Fenced rejection must not leave the cache empty under continuous takeover churn.
- [ ] [S16 · Guard replica refills](shared-state-guide.md#s16) — Commit on the primary, invalidate cache and lease, then miss against a lagging replica. The stale value must not re-poison the cache under a valid lease.

## Protect cache tiers

Use when caches face missing-key floods, single-key hot spots, bulk-scan pollution or shared memory eviction. Skip small local maps with bounded known keys.

**Trade-off.** Negative caches, LFU policies, local L1 copies and separate Redis pools add memory, rate-limit or invalidation work to prevent silent saturation or eviction.

- [ ] [S17 · Block missing-key floods](shared-state-guide.md#s17) — Flood lookups for both repeated and distinct random nonexistent keys, then create one of them. Origin load and cache memory must stay bounded while the newly created key becomes visible.
- [ ] [S18 · Relieve a hot cache key](shared-state-guide.md#s18) — Drive peak reads to one cached key at a 100% hit rate. Measure one shard’s CPU and prove adding shards alone does not fix it.
- [ ] [S19 · Isolate eviction domains](shared-state-guide.md#s19) — Fill disposable cache memory to its limit. Active sessions, job leases, rate limits and deduplication keys must never be evicted.
- [ ] [S20 · Resist scan eviction](shared-state-guide.md#s20) — Stream a one-off cold-key scan larger than cache memory while hot keys are read steadily. The hot working set must survive without collapsing hit rate.

## Shape cache keys

Use when one shared entity edit could invalidate many per-user or derived cache entries. Skip independent single-owner keys.

**Trade-off.** Normalizing cache keys or checking an epoch adds a small read hop to avoid `O(N)` invalidation storms and partial-failure drift.

- [ ] [S21 · Bound invalidation fan-out](shared-state-guide.md#s21) — Edit one shared role or org setting affecting 10,000 users and kill the invalidator halfway. Stale entries must clear in `O(1)` writes without regressing on epoch eviction.

## Replicate and fail over

Use when a primary replicates to standbys, routes reads across replicas or promotes a replacement primary. Skip a single un-replicated node.

**Trade-off.** Synchronous quorums and consensus leases prevent committed data loss and split-brain writes at the cost of commit latency and strict quorum availability.

- [ ] [S22 · Stall a sync replica](shared-state-guide.md#s22) — Pause one standby under write load. Verify quorum semi-sync commits survive without stalling all writes or silently dropping durability.
- [ ] [S23 · Enforce monotonic reads](shared-state-guide.md#s23) — Route a non-writing session across a caught-up replica and a lagging replica, then fail the first. Observed state must never move backward.
- [ ] [S24 · Prevent failover ID reuse](shared-state-guide.md#s24) — Commit rows with external cache or provider receipts, then promote a lagging standby before WAL arrives. New writes must never collide on recycled IDs.
- [ ] [S25 · Fence a deposed primary](shared-state-guide.md#s25) — Isolate the primary and trigger failover while a writer holds an open primary connection. Old-primary writes must fail closed before the standby accepts writes.

## Shard horizontally

Use when single-domain write load, storage or recovery outgrows one vertically scaled primary after functional splits. Skip workloads a single primary and read replicas can serve.

**Trade-off.** Co-locating a tenant’s data preserves single-tenant ACID and joins while requiring hot-tenant isolation, directory routing for secondary lookups and logical-shard rebalancing.

- [ ] [S26 · Choose a shard key](shared-state-guide.md#s26) — Benchmark tenant-local joins, write spread and one celebrity tenant at 100× median load. Co-locate single-tenant ACID and isolate hot tenants from neighbors.
- [ ] [S27 · Route a cross-shard lookup](shared-state-guide.md#s27) — Query by a non-shard key while one shard is down, and race duplicate secondary keys across two shards. Avoid full-cluster scatter-gather and cross-shard duplicates.
- [ ] [S28 · Bound rebalance movement](shared-state-guide.md#s28) — Add one node to a four-node cluster. Verify key movement stays near 1/(N+1) without hot-shard skew or multi-table re-bucketing downtime.
- [ ] [S29 · Catch up live migrations](shared-state-guide.md#s29) — Compare live primary write inflow against target replay throughput before starting logical replication. Bound WAL slot growth and pick a strategy that converges.
- [ ] [S30 · Settle cross-shard transfers](shared-state-guide.md#s30) — Crash a cross-shard transfer before and after the coordinator commit point, then race a delayed abort against settlement. Abort pending holds cleanly and roll committed transfers forward idempotently.

## Distribute across regions

Use when users in distant regions write shared state or require regional data residency. Skip single-region deployments without cross-region writers.

**Trade-off.** Pinning each tenant to a home region preserves local ACID writes, residency and blast-radius isolation at the cost of cross-region routing and tenant moves.

- [ ] [S31 · Pin regional write authority](shared-state-guide.md#s31) — Race two distant regions writing a shared seat cap or unique email during cross-region lag. Separate append-only UUID logs from mutable invariants and pin each tenant to one authoritative region.
