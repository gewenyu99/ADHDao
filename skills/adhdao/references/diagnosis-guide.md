# Diagnosis and overload · Cases

[Short checks](diagnosis.md) · [Playbook](diagnosis-playbook.md)

- [N01 · Wrong values](#n01)
- [N02 · Measure an incident](#n02)
- [N03–N04 · Connection waits](#n03)
- [N05–N06 · Runtime pressure](#n05)
- [N07 · Slow calls and timeouts](#n07)
- [N08–N09 · Admission and recovery](#n08)
- [N10 · Restore traffic](#n10)
- [N11–N12 · Limit admitted work](#n11)
- [N13–N14 · Push back on producers](#n13)

## N01

**Trace a wrong value.** A valid zero-hour limit can become the default after a truthiness check. Fixing the display leaves the wrong value stored.

**Verification.** Predict input and output at each boundary. Compare decoded request, service value, authoritative row, response and rendered value. Include an alternate writer. Place the regression assertion where the first divergence occurs. Confirm from a trace that the failing request took the suspected path, or label the path a hypothesis.

## N02

**Match an incident pair.** A new release can look slower because it serves larger tenants. A rollback can hide that accepted jobs never completed.

**Verification.** Hold region, payload and load fixed. Compare queue, handler and retry spans by safe request ID. Compute rates with failed attempts included. After mitigation, reconcile accepted IDs, pending age, losses and latency for that cohort. Feed the metric a known input and confirm it moves as expected. If a stable reproducer exists, bisect revisions to the first bad one and confirm its parent passes.

Check what changed at onset, including workload, exhausted resources and the telemetry itself. Cohort A fails 90 of 9,800 uploads and B fails 10 of 200. A ranks first by failures. B ranks first by risk, at 5% against 0.92%. Report both and keep the cause separate. With only selected failures, claim only about that sample and ask for eligible counts and matched successes.

Follow [incident steps](incidents.md) for onset, identifiers, the three roles, a request to copy and proof of recovery.

## N03

**Double the page.** Each 3 ms lookup can stay below a slow-query threshold. Forty sequential calls still cost at least 120 ms of query time. Calls that grow with the rows are repeated calls, also called `N+1`. So are many calls that stay flat, such as one per column or permission. If the count is small and flat, look inside one call or at the work done on its result.

**Verification.** Count SQL and HTTP calls per request at two page sizes. Keep counting until the reply is sent. A serializer, lazy field, computed property or template can make calls after the handler returns. Count repeated query shapes, total wait and returned parent IDs. Compare one join, a batched child read and bounded concurrency on the same page. Check pagination, memory, row multiplication and a second caller’s latency.

Time the wait for a connection separately. Once the call has one, subtract the server’s execution time from the caller’s time. The rest is planning, the round trip, moving and decoding the rows and any queue between them. PostgreSQL’s `EXPLAIN ANALYZE` leaves out the cost of sending rows to the client and reports planning time apart from execution time. A lock wait can fall in execution or in the rest, so check for one before changing the statement.

Choose the fix by the shape of the data.

- **A join** takes one trip and, in PostgreSQL, one snapshot. It suits one match per row, such as an invoice’s customer. Two child lists multiply, so an invoice with 10 lines and 3 payments comes back as 30 rows. A row limit then counts those rows, not invoices.
- **A batch** reads the parents, then their children by a list of IDs. It suits child lists and wide parents. Each child type adds a trip, and a long list can hit a limit. PostgreSQL takes at most 65,535 parameters in one query, so split the list. The second read can also see newer data. In PostgreSQL, two SELECTs in one Read Committed transaction can differ. Use Repeatable Read if they must agree.
- **Bounded parallel calls** suit a source with no bulk read. They save time, not work.

Suppose an invoice page takes 130 ms to show 40 invoices with their customers. Three different causes give the same total. Each repeated call takes 3 ms, 2 ms of round trip and 1 ms of execution.

| Measured at 40 rows | Repeated calls | One slow statement | Busy pool |
| --- | ---: | ---: | ---: |
| Calls | 41 | 1 | 1 |
| Waiting for a connection | 0 ms | 0 ms | 117 ms |
| Round trips | 82 ms | 2 ms | 2 ms |
| Execution | 41 ms | 121 ms | 4 ms |
| Building the page | 7 ms | 7 ms | 7 ms |
| Total | 130 ms | 130 ms | 130 ms |

Now load 20 rows. Building the page still takes 7 ms. The slow statement’s execution falls to 61 ms. The busy pool’s wait depends on other requests, not on the rows. Here it stays the same.

| Measured at 20 rows | Repeated calls | One slow statement | Busy pool |
| --- | ---: | ---: | ---: |
| Calls | 21 | 1 | 1 |
| Total | 70 ms | 70 ms | 130 ms |

One measurement separates each pair.

| Pair | Measure | Result |
| --- | --- | --- |
| Repeated calls or one slow statement | Calls at both sizes | 21 then 41, against 1 and 1 |
| One slow statement or a busy pool | Wait for a connection | 0 ms against 117 ms |
| Repeated calls or a busy pool | Calls at 40 rows | 41 against 1 |

Time alone cannot separate the first two. One cause can also feed another: 41 calls on one connection can hold it for 123 ms while other requests wait. For a busy pool, find the holder next ([N04](#n04)).

## N04

**Cancel while checked out.** Pool saturation can come from slow SQL, time spent holding an idle connection or a leak. Raising the cap hides the cause. Find who holds the connections. Look for a call to another service inside a transaction ([G16](guarantees-guide.md#g16)), a result nobody finished reading and an error path that never returns the connection.

**Verification.** Compare acquisition, checkout duration, database time and unrelated waits. Observe outstanding borrowers and open transactions after each failure. Verify a waiting request proceeds and post-load occupancy returns to baseline.

List what is still open, oldest first. Include requests, checkouts and transactions. Work that never ends has no finished span, so a list of slow finished requests leaves it out. PostgreSQL records when each open transaction began and shows `idle in transaction` when one is open but running nothing. A session on `ClientWrite` is waiting to send to the client. A slow reader and a slow network look the same there. Check both, and the size of the result, before tuning the statement.

## N05

**Probe a stalled process.** An awaited 800 ms read can leave the event loop idle. An 80 ms synchronous decode can delay every caller sharing that thread.

**Verification.** Vary payload size with fixed dependency delay, then vary delay with fixed payload. Compare event-loop delay, samples and the probe. Benchmark chunking or offloading against identical output, throughput and peak memory.

## N06

**Distinguish retained memory.** A larger resident set can reflect buffers, allocator reuse or a cache warming once. New unique keys also change the workload.

**Verification.** Measure heap, external buffers and resident memory separately at stable boundaries. On a disposable replica, bound profiling overhead and inspect retaining paths. Release the suspected owner and repeat. A transient peak alone does not establish a leak.

## N07

**Locate the delay or timeout.** If the time grows with the number of rows, or requests wait for a connection, start with [N03](#n03). A single gateway status can hide connection setup, a full admission queue or a write that committed after the client left. Each observer sees only part of a call, so start from the affected caller’s clock. Compare with a success that matches in load, payload, protocol and connection reuse. Attribute delay only to an interval someone measured. Name the rest as an unexplained gap. A missing span stays a gap until you confirm that it would have been recorded. A span still open when the trace ends gives only a minimum duration.

Say who set the timer that expired first, when it starts, what resets it and what it covers. A caller can give up without receiving any response. A gateway can report its own wait or forward a timeout from another hop. Steady small writes can satisfy an idle timer while the overall deadline ([T06](tests-guide.md#t06)) still expires.

After a timed-out write, establish what finished, what is still running ([T07](tests-guide.md#t07)) and what is safe to repeat. Look up the original operation before sending it again ([A07](api-contracts-guide.md#a07)).

**Verification.** Compare fresh and reused connections. Separate DNS, connect, handshake, redirects, queue, first byte and transfer. Check how the observer counts pool waits, multiplexing and retries, then convert cumulative timestamps into intervals. Align clocks before subtracting times from two machines. Match the gateway’s upstream connect and response-header times to application receipt and handler start. Trace cancellation and final state. Compare occupancy and completions before extending any deadline.

Suppose a POST that saves an order returns 504. The caller made one attempt on a fresh connection and timed each milestone from its own start.

| Milestone | Timed-out call | Since previous | Matched success | Since previous |
| --- | ---: | ---: | ---: | ---: |
| DNS resolved | 8 ms | 8 ms | 8 ms | 8 ms |
| TCP connected | 20 ms | 12 ms | 20 ms | 12 ms |
| TLS ready | 50 ms | 30 ms | 50 ms | 30 ms |
| First response byte | 2,062 ms | 2,012 ms | 112 ms | 62 ms |

The extra 1,950 ms falls between TLS readiness and the first byte. The gateway set the 2,000 ms timer that expired. It covers connecting to the application and waiting for response headers. The gateway logged 3 ms to connect, which leaves 1,997 ms waiting. The other 12 ms falls outside that timer and is also unexplained.

The application has no record of this request. The 1,997 ms could be queueing, handler work, a query or the return path. A database graph that was slow in the same minute does not decide it, because nothing links that graph to this call. Next, check whether the application would have logged the request, then find its receipt and handler start.

The order may be saved, still in progress or never started. Look it up by its operation key and check for running work before sending it again.

## N08

**Spend the last token.** A minute boundary may admit two full bursts a millisecond apart. An expensive operation can also cost more than any bucket can hold.

**Verification.** Define tenant, operation weight, burst and window. Test either side of the boundary, concurrent debit and a clock step. Sum accepted cost across instances. Check a quiet tenant and the most expensive permitted request. If instances hold local shares, crash one and check that its unused share is reclaimed once.

Say who spends the quota, what one unit is and whether an attempt, a start or a completion is charged. A per-user limit grows with every user a tenant adds. If the cost is known only at the end, reserve a bounded amount first and settle it once. Lose the settlement reply and replay it. Lose a grant reply and resolve it before returning the permit.

A missed heartbeat does not prove that an instance left its share unspent. Expire or fence the share before granting it again.

## N09

**Lose the quota store.** Admitting all requests protects availability but can exhaust a shared dependency. Refusing everything can block unrelated critical work.

**Verification.** Name the fallback per operation. Hold the store unavailable, measure decisions, suggested retry delay and useful completions by tenant. Restore it under load. Check debt, expiry of idle keys and the first recovered window.

Replace the store with an empty one. A hard quota must not silently start again from zero use.

## N10

**Reopen a dependency.** Closing the circuit on the first success can release the entire backlog onto a recovering server. A global breaker can also suppress a healthy route.

**Verification.** Record sample size, time window and scope. Check probe concurrency and the next failure transition. Compare useful completions, oldest age and requests still running after timeout on the failed route and a healthy control.

Choose what counts as a failure. One tenant’s invalid requests should not open the circuit for everyone. Calls that the breaker refused say nothing about the dependency. Slow successes may.

Fifty replicas sending ten probes each make 500 calls, so cap probes across the fleet. Fail a probe, then slow the dependency again during the ramp. Traffic must pause or the circuit must reopen each time. Ignore a late success from a call made before the circuit reopened.

## N11

**Size the burst.** A bucket of 100 that refills at 100 per minute can admit 200 in its first minute, 100 at once and 100 as it refills. A fixed window of 100 per minute can admit 200 within a moment of the reset. Neither enforces 100 in any 60 seconds.

**Verification.** Write the promise first. A bucket admits at most its capacity plus the refill rate times the elapsed time. Size the capacity from the burst the dependency can absorb and the refill from its sustained rate. Freeze the clock, drain the bucket, advance a fraction of a refill and check the count. Leave it idle for hours. It must hold no more than its capacity. Step the clock back and restart mid-drain. Neither may create credit. A request larger than the bucket needs a clear refusal or another route.

For a strict rolling limit, keep the times of the last 100 admissions per key and decide in one atomic step. Test just before, at and after the oldest one expires. Keep equal timestamps separate. Counts per second blur the edge, so measure the worst overshoot before accepting them.

## N12

**Cap work in flight.** At 100 starts per second, work that slows from 50 ms to 2 s goes from 5 running at once to 200. The rate limit never trips. A caller that times out can also free its slot while its query still runs.

**Verification.** Hold arrivals steady and stall the dependency. Count work running at the dependency, not callers waiting for it ([C21](capacity-guide.md#c21)). Cancel one request in the queue and time out one after dispatch. Return a slot when its work ends or its cancellation is confirmed ([T07](tests-guide.md#t07)). Kill a worker that holds a slot. Reclaim it only once its work can no longer run. Bound the wait for a slot by the caller’s deadline ([T06](tests-guide.md#t06)).

## N13

**Stall the sink.** A bounded queue protects little if every blocked sender still holds a request body, a thread or a connection. CPU can stay low while memory and waiting callers grow.

**Verification.** Stall the last stage. At each hop record work taken in, work finished, oldest age, bytes held and time blocked. Find the first resource to fill ([C22](capacity-guide.md#c22)). Check that broker prefetch and unsent messages are bounded too. If the source cannot pause, refuse work at the entry ([N14](#n14)) or store it durably. Resume the sink. Blocked senders must wake, release what they hold and drain. For exports use [P07](pagination-guide.md#p07).

## N14

**Shed before acceptance.** Refusing a request before any work starts is cheap. Dropping a job after accepting it breaks a promise, even if the caller has left. Refusing by arrival order can also turn away a payment to keep a report refresh.

**Verification.** Rank in advance which work can wait, degrade or be refused. Overload the service. Refuse before fan-out and check that no row, job or effect exists. Use 429 for a caller over its quota and 503 for a service short of capacity. Give each a stable reason and a retry hint.

Then overload it right after a durable acceptance and crash before the reply. The original ID must lead to a finished job or a clear failure ([A09](api-contracts-guide.md#a09), [A13](api-contracts-guide.md#a13)). Status lookups must keep working while intake is closed.
