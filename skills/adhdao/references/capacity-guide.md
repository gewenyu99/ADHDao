# Capacity planning · Cases

[Short checks](capacity.md) · [Playbook](capacity-playbook.md)

- [C01–C04 · Set targets](#c01)
- [C05–C06 · Locate the bottleneck](#c05)
- [C07–C08 · Trace latency](#c07)
- [C09–C10 · Prove freshness](#c09)
- [C11–C15 · Estimate peak demand](#c11)
- [C16–C18 · Size queues](#c16)
- [C19 · Protect neighbors](#c19)
- [C20–C23 · Budget connections](#c20)
- [C24–C27 · Measure batches](#c24)
- [C28–C31 · Size storage](#c28)
- [C32 · Stop scaling](#c32)
- [C33–C34 · Survive routing loss](#c33)
- [C35–C37 · Bound stale reads](#c35)
- [C38–C39 · Recover the log](#c38)
- [C40 · Climb the scaling ladder](#c40)

## C01

**Set loss limits.** A delayed analytics event, a lost event and two dashboards disagreeing about the same window have different consequences. Size the burst buffer from the allowed delay and admitted loss budget. An immediate authorization decision may require rejecting work instead of deferring it.

**Verification.** Identify who suffers under overload and for how long. Separate response latency, data freshness, consistency and durability. Set limits on delays, losses and recovery time before choosing between more capacity, buffering and explicit rejection.

## C02

**Measure useful results.** Timing out every slow call can improve the successful-request percentile while a larger share of users get no result. If 990 of 1,000 eligible requests succeed and 980 finish successfully on time, the timely-success rate is 98%. Report the two component metrics too.

Retries can add load and save little. If 200 retries rescue 10 operations, the retry yield is 5%.

**Verification.** Specify the time window, measurement point and denominator. For a timely-success objective, divide successful completions within the deadline by all eligible attempts, including failures and timeouts. Track success rate and latency percentiles separately for diagnosis. Check that shortening a timeout cannot disguise lost completions.

Record first attempts, retries, operations rescued, retries suppressed by reason, time left at dispatch and commits after the deadline. Define yield as operations rescued divided by retries sent. Keep operation IDs in traces. Metric labels need a small fixed set of values, such as dependency and reason.

## C03

**Find affected tenants.** One tenant can lose every request while the global rate still passes. A single high-volume tenant can also dominate the average. Inspect both traffic share and affected populations, including the number of observations behind each tail rate.

**Verification.** Compare request-weighted results with the share of users and tenants meeting their own targets. Inspect counts alongside rates, especially for power users and low-volume tenants. Test whether a global pass could hide one customer losing all access.

## C04

**Classify failures.** A fast acknowledgement does not establish that a revoked employee lost access before the promised deadline. Tie each objective to the workflow and affected population. Distinguish internal alert thresholds from a contractual window with consequences.

**Verification.** Compare the impact of a failed dashboard refresh with a failed payment. Break out critical workflows and any relevant service tiers. Distinguish the observed metric (SLI), the internal target (SLO) and any customer commitment with consequences (SLA). Verify which population each protects.

## C05

**Normalize demand.** At 10,000 events/s and 2 kB per event, average payload ingress is 20 MB/s in decimal units. Three full downstream copies move another 60 MB/s before retries and protocol overhead. Batching cuts requests without reducing those payload bytes.

**Verification.** Label measured and assumed values. Convert daily volume to average events per second. Use bytes per event during peak periods to estimate peak payload bandwidth. Account separately for requests, per-event work, internal transfers, fan-out, replication and egress.

## C06

**Find the bottleneck.** A consumer processing 5,000 jobs/s that each use three database writes needs 15,000 writes/s. A database sustaining 9,000 writes/s caps that stage at 3,000 jobs/s. More consumers can increase contention when the bottleneck has already shifted.

**Verification.** Convert measured capacity at each stage into equivalent input events per second under a realistic mix. Include dependent services and shared resources. Check whether increasing the proposed resource actually improves end-to-end throughput.

## C07

**Trace tail latency.** Three parallel reads requiring all results finish when the last one completes, including queue time and differing starts. Per-service percentiles cannot be added to obtain end-to-end p99. Shared slowdowns suggest saturation. Delay-triggered hedges require safe work, spare capacity and cancellation.

**Verification.** Compare slow and normal traces with similar tenants, payloads, regions and load. Count actual blocking time. For parallel dependencies, estimate the next bottleneck after speeding one up. Measure end-to-end percentiles directly.

## C08

**Budget fan-out.** Ten independent providers each finishing on time 99% of the time give about 90.4% for all ten. Correlation changes the estimate. Consider returning verified partial results early, protecting the selected item during reranking, and setting separate deadlines for provider work and the screen.

**Verification.** Estimate how often one slow dependency delays the full result. Check the independence assumption against traces. Distinguish the deadline for a useful partial result from the deadline for completion. Make missing or stale data visible.

For n independent required calls with equal slow probability p, the chance of any slow call is 1 − (1 − p)ⁿ (for example, `1 - 0.99^64 = 47.4%` on a 64-shard scatter-gather query — [S08](shared-state-guide.md#s08), [S27](shared-state-guide.md#s27)). Compare actual traces before assuming independence. Time a partial response with one missing branch and verify the omission is labeled.

Planned fan-out is not retry load. If each of 1,000 operations needs two calls, 2,200 attempts are 1.1 times the 2,000 planned calls, not 2.2 times. Count operations separately.

For outbound calls, first ask whether the provider has a bulk API. One call for 40 items removes the fan-out. Check its size limit and whether it reports a result per item ([B01](batches-guide.md#b01)).

Next, read the client’s limits per host, in total and in its queue. The default may be none, as in Node’s HTTP agent and Go’s HTTP transport (`MaxConnsPerHost` is zero). A cap on connections is not a cap on requests, because one HTTP/2 connection can carry several at once. `Promise.all` sets no limit either ([T07](tests-guide.md#t07)). Cap the work in flight ([N12](diagnosis-guide.md#n12)).

Then add up the fleet. A cap of 50 calls in each of 12 processes allows 600 at once. Compare that total with the provider’s limit.

Give every branch the same deadline ([T06](tests-guide.md#t06)). Tell the caller which branches are missing, so it can tell a missing answer from an empty one. Check whether cancelling stops the work on the other side ([T07](tests-guide.md#t07)).

## C09

**Measure freshness.** A three-second worker can start twenty minutes after the directory changed. Starting the clock at dequeue hides most of the delay. Use source change time or a documented proxy, track clock uncertainty, and count outstanding operations after the deadline.

**Verification.** Start at the authoritative change and stop when its effect is observable. Record ingestion time separately. Count every eligible change once its deadline passes, including stuck and failed work. Verify that a fast worker cannot hide stale outcomes.

## C10

**Detect missing jobs.** An empty queue could mean every change arrived or the producer stopped before enqueueing. A durable record written with the source change catches missed publication. Independent comparison against the source catches missing records that queue statistics cannot reveal.

**Verification.** Record durable pending state and a deadline before processing. Alert on the oldest outstanding change per tenant. Reconcile against an independent source to catch events absent from the queue. Test a dead worker and a dropped event separately. For an outbox, separate one stuck event ([L12](delivery-guide.md#l12)) from one stopped consumer ([L13](delivery-guide.md#l13)).

## C11

**Check sampling intervals.** A service receiving 60,000 requests in a single second and none for the rest of the minute averages 1,000/s. A minute-level chart can make an overloaded service appear comfortably provisioned. Match the measurement interval to queue and scale-up response time.

**Verification.** Compare short and long windows, such as one second, ten seconds and one minute. Select a window that exposes bursts faster than the system can scale or buffer.

## C12

**Model repeated bursts.** A ten-minute peak creates sixty times the backlog of a ten-second peak at the same excess arrival rate. Two smaller bursts can overwhelm a system when they occur before the first backlog clears. Include recovery intervals in the demand trace.

**Verification.** Compare spike height, time above capacity and gaps between bursts. Test for a second spike before recovery. Model predictable and unscheduled peaks separately.

## C13

**Estimate peak demand.** A six-month maximum is evidence for that period. It cannot establish a century-scale return period or a new product launch peak. State which peaks the design must absorb and how traffic above that threshold will be handled.

**Verification.** Compare percentiles and maxima from comparable windows. Inspect busy days, per-tenant skew, seasonality and growth. State the observation period and uncertainty. Avoid claiming a rare return period from a short history.

## C14

**Recover hidden demand.** A server graph flat at 5,000/s could mean steady demand or a limiter rejecting everything above its ceiling. Compare edge attempts with admitted requests, completed operations and unique action IDs to separate hidden demand from retry amplification.

**Verification.** Compare attempted, admitted, rejected, dropped and completed traffic. Investigate flat throughput at a known ceiling. Look upstream for attempts missing from server telemetry.

## C15

**Combine shocks.** When half the workers fail, effective service speed falls at the same time as redelivery and retries increase arrivals. Test the actual recovery path including warming replacements. A system provisioned for peak only in steady state can fail during recovery.

**Verification.** Count retries separately from new work. Test a dependency slowdown or worker failure during a burst, including retry traffic and scaling delay. Verify that the service can recover.

Fail two callers together on one retry allowance ([T12](tests-guide.md#t12)). Check that new work and a small tenant still finish during the failure and after it. Alert when retries climb while useful completions fall. Cut the retry allowance first, then restore it in steps as completions recover.

## C16

**Size the backlog.** At 10,000 events/s in and 8,000/s out for 60 seconds, the queue gains 120,000 events. At 2 kB per event that is roughly 240 MB of payload. Include overhead and size variability before comparing with the broker limit.

**Verification.** With steady rates and no loss, update the queue for each interval as max(0, previous backlog + (arrivals/s − service capacity/s) × seconds). For variable rates, use successive short intervals. Check bytes as well as item count and specify what happens when full.

Account for explicit removals separately. Simulate reaching the byte limit. Compare admission, spill, rejection and actual loss with the stated policy.

## C17

**Calculate drain time.** A FIFO queue holding 500,000 events at 8,000 completions/s gives a new event about 62.5 seconds of work ahead. With 8,000 arrivals/s the backlog persists. If arrivals drop to 6,000/s the queue clears in about 250 seconds, assuming steady throughput.

**Verification.** At steady FIFO throughput, estimate wait for a new item using work ahead divided by service rate. Divide backlog by positive spare capacity to estimate time to clear. Equal or negative spare rates (`inflow >= replay`) never drain — a critical failure mode when starting logical-replication live migrations on a saturated primary where WAL slots fill disk or breach `max_slot_wal_keep_size` ([S29](shared-state-guide.md#s29)).

Size a queue from the deadline. With 1 s allowed, 200 ms of work and 50 ms of overhead, 750 ms remain for waiting. At 80 completions/s that is about 60 comparable jobs ahead. A queue of 200 waits 2.5 s when full, so its newest work is already late. Include time spent upstream and test with uneven jobs and slower service.

## C18

**Track queue age.** Ten stuck records can violate the freshness budget while queue depth looks harmless. High depth can also be normal for a fast bulk system. Pair age with completion rate and the source-to-visible delay of the affected tenant.

**Verification.** Monitor oldest queued item, queue depth, processing rate, utilization, errors and end-to-end delay together. Compare with the product's freshness target. Check whether aggregate numbers hide tenant-level delays.

## C19

**Isolate tenants.** A bulk customer can consume every queue slot, pool connection or downstream quota while the API layer remains healthy. Measure a quiet tenant's end-to-end latency during the flood. Per-tenant admission limits protect only the resources they actually govern.

**Verification.** At each shared API, queue, worker pool, database or downstream quota, flood one tenant while probing another. Verify the quiet tenant still meets its target and measure the cost of isolation.

## C20

**Count connections.** A pool of ten across twenty processes already permits 200 sessions. A rollout with ten additional processes raises this to 300 before jobs and operations. A transaction pooler can reduce server connections while breaking assumptions about persistent session state.

**Verification.** Map thread-local connections, per-process pools, database aliases and proxies to actual database sessions. Include background workers, maximum replicas and rolling deployment overlap. Reserve capacity for operations and recovery. Check that session-dependent features survive the chosen pooling mode.

## C21

**Estimate occupancy.** At 500 checkouts/s and 40 ms held, average demand is twenty connections. A pool of exactly twenty has little protection against variability. More connections can slow a saturated database. Find the throughput knee and the cost of waiting under realistic concurrency.

**Verification.** For each workload multiply completed checkouts per second by mean seconds held in steady state, then sum. Verify against measured occupancy. Load-test burst headroom and sustainable query concurrency separately from the server's open-connection ceiling. Call the result an estimate until a load test at that mix of requests has measured the headroom.

## C22

**Split database time.** A query taking 5 ms can sit behind a 200 ms pool wait because another handler holds a connection during an unrelated API call. Measure the intervals separately. A query optimization saves little if avoidable holding time dominates.

**Verification.** Trace pool wait, time from checkout to return and time executing SQL. Compare utilization and tail waits across reads, writes and exports. Stall a remote call while holding a connection to expose exhaustion even when database CPU is low. [N03](diagnosis-guide.md#n03) compares a pool wait with two causes that look the same from outside.

## C23

**Protect the pool.** A separate export pool can reserve connections for the API while both still compete for disk bandwidth. A database-wide workload cap may also be necessary. Exercise cancellation during both queue wait and execution and verify jobs can recover after load subsides.

**Verification.** Bound acquisition time and queue depth within caller deadlines. Cap long exports globally and per tenant. Saturate the export pool while testing interactive traffic. Measure shared CPU, disk and network pressure even when connections are isolated. Verify waiting jobs recover when capacity returns.

Compare export caps with reserved capacity under identical load. Track shared CPU, disk and network even with separate pools. Record which optional output may be omitted.

## C24

**Measure batch costs.** At 10,000 events/s, batches of 100 cut submission calls to about 100/s. Signature checks per request may fall while 10,000 validation and storage operations remain. Separate per-batch savings from compression and per-item work.

**Verification.** At a fixed event rate, divide by observed mean batch size for requests/s. Compare request overhead, per-byte transfer and per-event validation separately. Measure queue bytes and envelope overhead at equal event counts.

## C25

**Locate batching.** One 5,000-event job assigned to one CPU-bound worker leaves other workers idle. A large upload can be divided into smaller independently recoverable tasks if ordering and atomicity permit. Measure the cost of splitting and retaining progress.

**Verification.** Decide whether the SDK, queue and worker share the same batch size. Benchmark worker occupancy, memory and parallelism with realistic payloads before splitting work. Check whether fewer calls reduce time at the actual bottleneck.

## C26

**Limit batch delay.** Waiting for a full batch under low traffic can violate latency objectives. Retrying every row after a partial commit can duplicate successes. Use time and byte limits plus durable per-item results whenever the receiver allows partial completion.

**Verification.** Cap bytes, item count and time before flushing. Test sparse traffic, client exit with unsent events, one invalid item, partial acceptance and lost acknowledgements. Verify which events are retried, lost or duplicated.

## C27

**Isolate bad items.** A merge queue can fail only when two otherwise passing changes interact. Binary splitting isolates an independent culprit under stable conditions. When both halves pass on the same base, reproduce the combined failure and test interaction or nondeterminism.

**Verification.** Compare saved overhead with expected reruns, diagnosis time and delays for healthy items. In merge queues, reproduce a failed batch on a fixed base and test both halves. If both pass, investigate cross-half interactions and flaky tests before blaming one change.

## C28

**Size storage tiers.** If 99% of requests touch seven days, the last 1% may still account for most scanned bytes. Price each tier by stored bytes, access pattern and transfer costs. A fast seven-day tier needs headroom while old and new copies overlap.

**Verification.** Measure query frequency, bytes scanned and latency targets by data age. Multiply daily raw bytes by days in each tier. Account separately for compression, indexes, replicas and overlapping copies. Rare historical scans can dominate cost.

## C29

**Benchmark layouts.** A dashboard reading three columns across millions of rows and an endpoint fetching or updating a whole transactional record exercise fundamentally different storage engines. OLTP row stores (such as PostgreSQL) provide ACID transactions, `UNIQUE` constraints, foreign keys and fast point updates/deletes; OLAP column stores (such as ClickHouse `MergeTree`) gain speed from immutable sorted parts, sparse granule indexes, column pruning, homogeneous column compression and SIMD scans, while suffering part explosion on 1-row inserts (requiring Kafka/buffer batching), expensive asynchronous mutations and no OLTP transactions or `UNIQUE` enforcement. A materialized hourly result can bound repeated scans if its age meets the product contract.

**Verification.** Compare row and column layouts, partitioning, indexes and selective duplication on representative reads and writes ([G27](guarantees-guide.md#g27), [C40](#c40)). When evaluating a column store, benchmark batched ingest (never single-row OLTP writes), column-pruned analytical scans, mutation/delete frequency and cross-store CDC freshness against storage, write overhead and operational cost.

## C30

**Test the cutoff.** A query spanning the seventh day can count overlapping copies twice. A late event written only to the old tier can vanish after expiry. Establish ownership of the boundary, compare counts and sampled identities, and retain a recoverable source until verification.

**Verification.** Compare total savings with transfer, retrieval, compute and operational costs. Confirm the archive is readable and complete before expiring a fast copy. Test late events, interrupted transfers and queries spanning the cutoff for gaps or duplicates.

## C31

**Limit historical queries.** An asynchronous query still competes for compute, scan bytes and connections. An unbounded scan can make current dashboards unusable. Separate scheduling and resource budgets, and measure visible completion time for both traffic classes.

**Verification.** Decide which queries need interactive responses and which can run as jobs. Set completion targets, scan limits and cancellation behavior. Run an expensive historical query while measuring recent-query latency and ingestion lag.

## C32

**Set a scaling limit.** A hypothetical next order of magnitude is useful when it exposes the next limit. Tie investment to the forecast, failure model and acceptable cost. State the measured trigger for revisiting the design so the decision can be reversed as demand changes.

**Verification.** State the required peak, latency budget, acceptable failures and cost ceiling. Compare them with sustained capacity measured during normal operation and the failures the service must tolerate. If the design meets those goals, identify the first likely bottleneck, a measurable trigger and the next affordable intervention.

## C33

**Replace one instance.** An interchangeable application replica can be added easily while each new replica opens another connection pool. Losing a local cache adds origin traffic at the same time. A monolith can scale horizontally until a shared dependency or coordination rule becomes limiting.

**Verification.** Route the next request to a different server after losing the first. Distinguish disposable caches from session or job state needed for correctness. Recheck downstream connection and throughput limits as instances scale out.

## C34

**Test failover.** A load balancer selects an available backend for an immediate response. A queue buffers deferred work and changes when completion becomes observable. A routing decision cannot create downstream capacity. Bound outstanding work and define rejection before overload spreads.

**Verification.** Route synchronous requests within the response deadline and queue deferrable work when useful. During failover, include the load balancer, health detection delay, cached addresses, remaining capacity and dependency saturation.

Under the same uneven load compare affinity and least-busy routing. Price each synchronous hop. Fail one zone and track cached routes, health checks, reconnects and time to first successful request. Verify monitoring survives that loss. Compare peak demand with surviving capacity at each layer.

## C35

**Set read guarantees.** Freshness belongs to each business invariant, not the database table or JSON blob that groups fields together. A cached fare can be useful for discovery if the customer sees its age and the price is revalidated before purchase, and an org display name can tolerate a long TTL if the product allows it, while a revoked admin or SSO kill-switch inside the same 1-hour org-config blob silently violates security bounds. Specify stale limits independently for each invariant and split high-consistency fields into separate keys or authoritative reads ([S04](shared-state-guide.md#s04)).

**Verification.** State how long each read may be stale and the consequence of a stale result. Test revocations and kill-switches separately from display metadata and analytics. Avoid weakening a guarantee without a measured reason and an acceptable business outcome.

## C36

**Measure cold load.** At 50,000 lookups/s and a 99% hit rate the origin sees about 500/s on average. Under a Redis outage or cold restart, miss rate jumps 100× while origin query time `W` climbs under load; by Little’s Law (`L = λ × W`, [C21](#c21)), required DB connections explode past the pool ceiling and take down writes and healthy endpoints too. Share refreshes only for equivalent inputs, including fare class and passenger context. Local sharing still allows one origin call per instance.

**Verification.** Estimate origin reads per key and overall from measured miss rates, and compute `λ_miss × W_db` against the DB pool size at 0% hit rate. Test expiry, eviction, restart, warm-standby cache failover (preserving working-set warmth while replaying recent invalidations) and cold cache outage. Enforce DB pool bulkheads capping cache-rebuild concurrency separately from critical writes ([C23](#c23)), fast load shedding (`503` with server-side jittered `Retry-After` paired with client retry budgets capping retries at +10–20% so retry storms cannot lock the origin in metastable overload — [T12](tests-guide.md#t12), [N10](diagnosis-guide.md#n10)) and optional bounded L1 stale fallback strictly for non-security fields. Verify coalesced requests stay within origin capacity across all instances. Randomizing expiry across many keys cannot protect a single viral key.

## C37

**Race cache fills.** A read started before a redirect or record update can return after cache invalidation and repopulate the old destination or value. Version-aware publication or a guard against stale fills prevents resurrection. A TTL bounds some failures only if stale work cannot keep resetting it. After a delete there is no cached version left to compare: issue a unique non-reusable token on each miss (for example, native Memcached leases or Redis `SET {key}:lease <token> NX PX <ttl>` with non-empty `{key}` Cluster hash tags), remove it atomically with the invalidation (`DEL {key} {key}:lease`), and check it in the same atomic step that stores the value (see [Shared state playbook](shared-state-playbook.md)). Never reuse a token; a counter that restarts after deletion can let an old fill match. Immutable versioned keys (`org:123:v8`) eliminate overwrite races on cached payloads altogether ([G18](guarantees-guide.md#g18)), shifting the freshness problem to version discovery.

**Verification.** Pause an old read, commit an update, invalidate (deleting both value and lease token where fenced), then release the stale fill and confirm obsolete data cannot reappear beyond its allowed lifetime. On clustered Redis verify `{key}` hash-slot co-location for multi-key `DEL` and Lua scripts; also verify bounded waiter fail-fast ([S14](shared-state-guide.md#s14)), lease-TTL headroom ([S15](shared-state-guide.md#s15)) and primary/LSN-guarded refills ([S16](shared-state-guide.md#s16)). Exercise stale refresh and failed refresh paths where applicable.

## C38

**Check replay limits.** In a retained event log, a consumer position describes progress. It does not remove the records. A consumer that falls behind the retained range needs a rebuild or a documented loss policy. Compare outage duration plus catch-up time to effective retention under peak byte rates.

**Verification.** Compare group progress per partition with the earliest retained offset and the remaining time and byte limits. Test recovery after an outage long enough to exhaust retention. Distinguish resetting a consumer bookmark from deleting data.

Check the busiest partition against time and byte limits, segment cleanup and compaction. Record whether the expected replay still exists after outage plus catch-up. Rebuild without altering another group’s progress.

## C39

**Crash at checkpoints.** Checkpointing before a payment can skip the payment on restart. Checkpointing after it can repeat a payment whose reply was lost. Coordinate the effect and progress when possible, or use a durable effect identity and reconcile before replay.

**Verification.** Crash before and after recording progress and before and after persisting the external effect. Verify that a replacement worker resumes at a safe position and that replay avoids double counting or skipping work.

## C40

**Climb the scaling ladder.** Adding read replicas scales read throughput without scaling writes: every replica must still replay 100% of the primary’s write WAL, maintain every index and consume primary WAL-sender bandwidth. Jumping prematurely to horizontal sharding gives up local ACID transactions, foreign keys, unique constraints and single-hop joins across rows when a simpler rung would remove the bottleneck.

**Verification.** Separate read CPU/IOPS saturation from write WAL volume, lock contention and working-set memory ([C06](#c06)). Climb and benchmark in strict order before approving horizontal sharding: (1) query plans, composite/covering indexes ([D15](relational-design-guide.md#d15)–[D18](relational-design-guide.md#d18)), transaction connection pooling ([C20](#c20)–[C23](#c23)), async outbox off-loading and targeted caching ([S03](shared-state-guide.md#s03)–[S21](shared-state-guide.md#s21)); (2) vertical scaling onto modern single-box hardware (local NVMe, multi-hundred-GB RAM holding hot indexes, 64–128+ vCPUs, sufficient for millions of CRUD users on one primary); (3) functional partitioning (extracting independent high-write subsystems such as `audit_events`, `webhook_deliveries` or telemetry onto separate databases while keeping each domain’s joins local); and (4) horizontal sharding ([S26](shared-state-guide.md#s26)–[S28](shared-state-guide.md#s28)) only after demonstrating a single domain’s write throughput, RAM working set or backup/recovery window exceeds the largest viable single primary ([G08](guarantees-guide.md#g08), [G27](guarantees-guide.md#g27)).
