# Capacity planning

Open an ID for the case and verification steps.

## Set targets

Use when demand, deadlines or tolerated loss drive a decision. Skip tuning without a workload or outcome.

**Trade-off.** Headroom reduces missed deadlines but may sit idle outside peaks.

- [ ] [C01 · Set loss limits](capacity-guide.md#c01) — Specify who suffers from overload. Set separate bounds for loss, delay, stale reads and recovery.
- [ ] [C02 · Measure useful results](capacity-guide.md#c02) — Rescore identical attempts with a shorter timeout. Dropping slow requests must never improve the timely-success rate. Count operations saved per retry.
- [ ] [C03 · Find affected tenants](capacity-guide.md#c03) — Compare traffic-weighted success with the share of tenants meeting target. Show counts for the smallest cohort.
- [ ] [C04 · Classify failures](capacity-guide.md#c04) — Separate a failed critical write from a delayed dashboard. Name the measured rate, internal target and customer commitment.

## Locate the bottleneck

Use when one input can create multiple writes or calls. Skip fixed-cost work with unchanged throughput.

**Trade-off.** Reducing cheap operations can leave the expensive stage untouched.

- [ ] [C05 · Normalize demand](capacity-guide.md#c05) — Convert requests into events, bytes and downstream writes at peak. Include fan-out and retries at the stage paying for them.
- [ ] [C06 · Find the bottleneck](capacity-guide.md#c06) — Express each stage’s capacity in equivalent inputs per second. Check the proposal relieves the limiting stage.

## Trace latency

Use when slow calls, missing jobs or parallel dependencies affect completion. Skip throughput-only estimates.

**Trade-off.** Parallel calls reduce serial delay while exposing the request to the slowest required branch.

- [ ] [C07 · Trace tail latency](capacity-guide.md#c07) — Trace a slow request against a matched control. Account for overlapping spans. Identify the last required result.
- [ ] [C08 · Budget fan-out](capacity-guide.md#c08) — Add up calls in flight across the fleet. Compare them with the client’s and the provider’s limits. Drop one branch. Time the useful partial result and complete result separately. Verify missing data is visible.

## Prove freshness

Use when visible state follows an asynchronous change. Skip synchronous results fully visible at return.

**Trade-off.** Queue telemetry costs less than independent reconciliation but misses events that never arrive.

- [ ] [C09 · Measure freshness](capacity-guide.md#c09) — Time from source commit to user visibility. Count stuck and failed changes once their deadlines expire.
- [ ] [C10 · Detect missing jobs](capacity-guide.md#c10) — Kill a worker, then drop an event before enqueue. Compare accepted IDs outside the queue with visible outcomes.

## Estimate peak demand

Use when burst shape or dependency failure could change provisioning. Skip capacity-neutral changes.

**Trade-off.** Long averages stabilize estimates but hide bursts that arrive before scaling can react.

- [ ] [C11 · Check sampling intervals](capacity-guide.md#c11) — Compare one-second, ten-second and minute peaks with scale-up time. Identify which window hides a deadline breach.
- [ ] [C12 · Model repeated bursts](capacity-guide.md#c12) — Send another burst before the first drains. Count remaining debt and time above capacity.
- [ ] [C13 · Estimate peak demand](capacity-guide.md#c13) — Compare peak percentiles across similar seasons and tenants. State which growth assumptions lack observations.
- [ ] [C14 · Recover hidden demand](capacity-guide.md#c14) — Reconcile attempted, admitted, dropped, rejected, completed and pending work over one interval. Find demand missing upstream.
- [ ] [C15 · Combine shocks](capacity-guide.md#c15) — Remove a worker during the burst. Add measured retry load. Check useful completions before new capacity arrives.

## Size queues

Use when work accumulates, competes for service or expires. Skip unbuffered operations without deferral.

**Trade-off.** Queues absorb short spikes by trading deadline margin for space.

- [ ] [C16 · Size the backlog](capacity-guide.md#c16) — Carry existing depth across rate changes. Convert peak depth to bytes. Fill the buffer and check rejection, spill or loss.
- [ ] [C17 · Calculate drain time](capacity-guide.md#c17) — Compute FIFO wait from service rate and drain time from spare rate. If spare capacity is zero, the queue cannot drain.
- [ ] [C18 · Track queue age](capacity-guide.md#c18) — Measure age and end-to-end delay together. Move work out of the queue and verify downstream stalls remain visible.

## Protect neighbors

Use when tenants contend for shared resources. Skip dedicated resources without a common limit.

**Trade-off.** Reservations protect small tenants but can leave spare capacity idle.

- [ ] [C19 · Isolate tenants](capacity-guide.md#c19) — Flood one tenant while holding another steady. Check the second tenant’s latency, failures and oldest job.

## Budget connections

Use when replica count, pool mode, checkouts or hold time changes. Skip local work that borrows no connections.

**Trade-off.** Extra connections can shorten checkout waits and worsen database contention.

- [ ] [C20 · Count connections](capacity-guide.md#c20) — Sum actual server-side pools at maximum rollout overlap. Include workers, aliases and operator reserve. Avoid double-counting proxies.
- [ ] [C21 · Estimate occupancy](capacity-guide.md#c21) — Multiply each workload’s checkout rate by mean hold time. Compare summed occupancy with a burst and the measured latency knee. Until a load test, call it an estimate.
- [ ] [C22 · Split database time](capacity-guide.md#c22) — Separate acquisition, hold, SQL, decoding and external waits. Locate why a fast query still blocks a borrower.
- [ ] [C23 · Protect the pool](capacity-guide.md#c23) — Saturate exports. Bound checkout wait per tenant, probe normal traffic and verify queues recover after load falls.

## Measure batches

Use when a batch boundary, flush policy or isolation strategy changes. Skip unchanged grouping with no timing effect.

**Trade-off.** Batching saves dispatch work but increases delay and replay cost.

- [ ] [C24 · Measure batch costs](capacity-guide.md#c24) — Hold volume fixed. Divide by actual mean batch size. Split envelope cost from per-item work and bytes.
- [ ] [C25 · Locate batching](capacity-guide.md#c25) — Vary SDK, queue and worker grouping separately. Measure which size improves throughput without exceeding memory.
- [ ] [C26 · Limit batch delay](capacity-guide.md#c26) — Send one item, an oversized item and a burst. Check flush time, partial acknowledgements and loss on client exit.
- [ ] [C27 · Isolate bad items](capacity-guide.md#c27) — Compare healthy savings with reruns and blocked work. Recombine two passing halves before clearing the full batch.

## Size storage

Use when retention, layout or historical access changes. Skip unrelated writes with the same footprint.

**Trade-off.** Cold storage can reduce rent while increasing scan and recovery cost.

- [ ] [C28 · Size storage tiers](capacity-guide.md#c28) — Multiply ingest by retention per tier. Include replication, indexes and overlap. Check peak partition limits and scan costs.
- [ ] [C29 · Benchmark layouts](capacity-guide.md#c29) — Run frequent and historical queries against both layouts. Compare bytes, latency, write amplification and repair work.
- [ ] [C30 · Test the cutoff](capacity-guide.md#c30) — Interrupt an archive transfer and send a late record at the cutoff. Verify readable coverage before deleting the hot copy.
- [ ] [C31 · Limit historical queries](capacity-guide.md#c31) — Run an expensive historical scan. Bound cost and cancellation time while measuring fresh queries and ingestion lag.

## Stop scaling

Use when a design proposes more capacity or another infrastructure layer. Skip unchanged designs without a capacity claim.

**Trade-off.** Extra headroom costs money and may delay a needed redesign.

- [ ] [C32 · Set a scaling limit](capacity-guide.md#c32) — Test sustained degraded throughput against peak, deadline and cost limits. Set the next observable trigger and lead time.

## Survive routing loss

Use when requests move between processes or zones. Skip fixed local processing with no alternate route.

**Trade-off.** Affinity improves reuse but can make failover more expensive.

- [ ] [C33 · Replace one instance](capacity-guide.md#c33) — Lose an instance and route the next request elsewhere. Check acknowledged state, duplicate work and shared-store pressure.
- [ ] [C34 · Test failover](capacity-guide.md#c34) — Remove a route under skewed traffic. Measure discovery delay, reused connections and time to first successful retry.

## Bound stale reads

Use when readers depend on a cached or replicated value. Skip a single current source with no other readers.

**Trade-off.** Caching cuts origin demand but increases the time to observe a change.

- [ ] [C35 · Set read guarantees](capacity-guide.md#c35) — Delay a replica after a write. Check visibility for the writer and another reader. Test revocation separately from counters.
- [ ] [C36 · Measure cold load](capacity-guide.md#c36) — Expire a hot key across instances. Count origin reads and waiting callers. Compare the burst with measured origin capacity.
- [ ] [C37 · Race cache fills](capacity-guide.md#c37) — Pause a read, write a newer value, invalidate and release the stale fill. Verify the freshness limit still holds.

## Recover the log

Use when retention or checkpoint timing changes. Skip leased tasks without a stream position.

**Trade-off.** More retained history buys time for repair at a storage cost.

- [ ] [C38 · Check replay limits](capacity-guide.md#c38) — Compare the oldest required offset with retention during outage plus catch-up. Exercise a missing history fallback.
- [ ] [C39 · Crash at checkpoints](capacity-guide.md#c39) — Crash immediately before and after both effect and checkpoint writes. On reassignment check for skipped or repeated effects.

## Climb the scaling ladder

Use when write throughput, storage growth or latency motivates adding replicas or splitting a database. Skip single-node changes with comfortable headroom.

**Trade-off.** Sharding scales writes horizontally at a permanent cost to cross-shard transactions, constraints and joins.

- [ ] [C40 · Climb the scaling ladder](capacity-guide.md#c40) — Separate read QPS from write WAL load. Exhaust query/pool tuning, vertical hardware and functional splits before sharding.
