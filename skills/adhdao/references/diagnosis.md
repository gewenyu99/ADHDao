# Diagnosis and overload

Open an ID for the case and verification steps.

## Wrong values

Use when an input is missing, defaulted or changes meaning. Skip slow requests with correct values.

**Trade-off.** One matched trace locates a transformation. Reproducing it across revisions costs more and can identify the introducing change.

- [ ] [N01 · Trace a wrong value](diagnosis-guide.md#n01) — Replay missing, null, zero and false through one build. Find the first value that changes meaning.

## Measure an incident

Use when errors vary by build, cohort or traffic mix, or begin without a known cause. Start with [incident steps](incidents.md). Skip a deterministic value mismatch without a frequency claim.

**Trade-off.** Rapid mitigation limits harm but can remove the evidence needed to explain it.

- [ ] [N02 · Match an incident pair](diagnosis-guide.md#n02) — Count failed / eligible operations by cohort. Replay a matched success and failure against both builds. Check recovery in the affected cohort.

## Connection waits

Use when request time grows with page size or connections remain busy. Skip CPU-only work that never acquires a pooled resource.

**Trade-off.** A join saves calls but can multiply rows. A batch avoids that and adds a trip and a second snapshot. Bounded parallelism still consumes pool slots.

- [ ] [N03 · Double the page](diagnosis-guide.md#n03) — Load 20 rows, then 40. Count every SQL and HTTP call until the reply is sent. If calls are few and stay flat, split the time into connection wait, round trip and execution.
- [ ] [N04 · Cancel while checked out](diagnosis-guide.md#n04) — Find who holds each connection and which checkout is oldest. Cancel during decoding, then fail a downstream call. All borrowed connections must return.

## Runtime pressure

Use when a process stalls or keeps growing under equal work. Skip a wait already isolated to a remote dependency.

**Trade-off.** Offloading can restore responsiveness but adds copying and scheduling. Measure before moving work.

- [ ] [N05 · Probe a stalled process](diagnosis-guide.md#n05) — Run a cheap health request beside the slow operation. Compare delay with CPU and dependency waits.
- [ ] [N06 · Distinguish retained memory](diagnosis-guide.md#n06) — Warm the process. Repeat equal work with identical keys. Compare memory after collection.

## Slow calls and timeouts

Use when a remote call is slow, or a client or intermediary abandons work. Skip explicit application rejections with no waiting.

**Trade-off.** Longer timeouts can raise useful completions or simply hold more connections.

- [ ] [N07 · Locate the delay or timeout](diagnosis-guide.md#n07) — Time one slow call and one success from the caller. Name the unmeasured gap, whose timer expired and whether the handler ever started.

## Admission and recovery

Use when quotas, overload shedding or dependency breakers change. Skip a fixed per-result limit with no shared allowance.

**Trade-off.** A central debit adds a hop. Local limits can multiply the allowance by the number of processes.

- [ ] [N08 · Spend the last token](diagnosis-guide.md#n08) — Freeze refill. Send two requests on different instances against one remaining allowance. Exactly one passes.
- [ ] [N09 · Lose the quota store](diagnosis-guide.md#n09) — Delay the limiter beyond its budget. Observe who still gets service and what waits.

## Restore traffic

Use when shared dependency failures trigger shedding or recovery probes. Skip independent hard limits without a breaker.

**Trade-off.** Probing too slowly delays recovery. Probing too fast can restart an outage.

- [ ] [N10 · Reopen a dependency](diagnosis-guide.md#n10) — Fail one dependency. Permit a bounded probe, fail it once, then restore service gradually.

## Limit admitted work

Use when a rate limit, burst allowance or concurrency cap changes. Skip work with a fixed small cost and no shared dependency.

**Trade-off.** A larger burst hides short spikes from callers and passes them to the dependency.

- [ ] [N11 · Size the burst](diagnosis-guide.md#n11) — Empty a full bucket, then keep asking for one minute. Compare the admitted total with the stated limit.
- [ ] [N12 · Cap work in flight](diagnosis-guide.md#n12) — Slow the dependency at a steady arrival rate. Running work must stay bounded and each slot must return once.

## Push back on producers

Use when a stage can fall behind or a service can refuse work. Skip a single synchronous call with no buffer or fan-out.

**Trade-off.** Refusing early keeps accepted work on time and turns some callers away.

- [ ] [N13 · Stall the sink](diagnosis-guide.md#n13) — Stop the last stage. Find the first stage that keeps accepting. Memory and waiting callers must level off.
- [ ] [N14 · Shed before acceptance](diagnosis-guide.md#n14) — Refuse one request before acceptance and crash after accepting another. The first leaves nothing. The second still finishes.
