# Failure paths and tests · Cases

[Short checks](tests.md) · [Playbook](tests-playbook.md)

- [T01–T04 · Inject I/O faults](#t01)
- [T05 · Restart a repair](#t05)
- [T06–T08 · Cancel safely](#t06)
- [T09–T12 · Bound retries](#t09)
- [T13–T15 · Prove test value](#t13)
- [T16–T18 · Control a race](#t16)
- [T19–T20 · Evaluate regressions](#t19)

## T01

**List I/O boundaries.** A single endpoint can acknowledge a database insert, a broker publish and a remote send at different times. Treat each as a boundary with a separate owner. An exception handler at the caller cannot establish whether the receiver committed.

**Verification.** Trace database reads and writes, remote calls, files, queues and acknowledgements. At every boundary identify who owns the effect, how success is observed, and which failures can escape handling.

## T02

**Vary fault timing.** A connection lost just before commit and one lost just after can present the same timeout. Record both possible durable states side by side. The first permits execution and the second requires replay protection. Missing evidence is itself a design finding.

**Verification.** Consider rejection before execution, interruption in flight, partial completion, success followed by a lost response, and a crash between effects. Record what the caller knows versus what actually changed. Identify a safe recovery for each distinct outcome.

In the refused run, verify no resources stay checked out and the same operation can start cleanly.

## T03

**Reorder results.** A valid response arriving after a newer response can be more damaging than an explicit error. Simulate both delays and malformed success payloads. Assert which state wins and whether resources held by the late operation are released.

**Verification.** Check hangs, cancellation followed by late success, duplicate or reordered delivery, stale responses and malformed data where credible. Verify deadlines, cleanup and protection from late writes.

## T04

**Check before retrying.** A gateway can charge an account and lose the reply. Reusing a trace ID only helps if the receiver enforces a stable operation identity. Give the caller an observable receipt or an authorized reconciliation path before permitting another charge.

Sort the failure before checking the clock. After a definite rejection, stop until the input or state that caused it changes. A refusal before work began or a confirmed rollback can run again if nothing outside it took effect. A lost reply stays unknown until a receipt or lookup settles it.

**Verification.** For an ambiguous result, replay with the same logical identity. Check whether the receiver can deduplicate or the caller can reconcile before trying again. Trace what happens if the effect succeeded but the acknowledgement vanished. Run a definite rejection beside it and expect one call and no effect. Compare stored effects with what the customer sees. Name who settles each unknown result and by when.

## T05

**Break recovery.** An abandoned lease allows another worker to resume, but a crash after the second worker acquires it may strand the item again. Bound claim age, ownership renewal and escalation. Make sure one poisoned item cannot consume every available attempt.

**Verification.** Name who detects stalled work, where a replacement finds it, when automatic retries stop and who reconciles unresolved effects. Force a second crash during recovery. Verify one intended effect, no missing work, and a bounded time to recover or alert.

## T06

**Share one deadline.** With 250 ms allowed and 210 ms already spent, 40 ms remain for the whole path. A 35 ms attempt plus 10 ms for response handling cannot fit. Independently resetting timeout clocks on parallel calls hides queueing and late starts.

A planned wait counts too. With 500 ms allowed, 50 ms reserved for the reply and 320 ms spent, a 100 ms wait leaves 30 ms. If an attempt needs at least 80 ms, skip the retry and the wait.

**Verification.** Pass the remaining budget through each hop. Reserve time for the reply. Include queueing, backoff and cleanup when deciding if a retry has a realistic chance of finishing. Test that a slow first step leaves less time for later calls.

Measure with a monotonic clock and check again after each wait, because a sleeper can wake late. Deduct connection checkout and setup. Charge parallel calls for elapsed time, not the sum of their durations. Between hosts, send the time left and allow for transit. An absolute deadline also needs room for clock error. A local timeout may shorten the caller’s deadline but never extend it.

Count outbound calls with a controlled clock. The case above sends no retry. With 270 ms spent, exactly 80 ms remain and one retry goes out. When none fits, return at once and say whether the outcome is known. Finishing later needs a durable job ([A09](api-contracts-guide.md#a09)).

## T07

**Find orphaned work.** Returning a timeout can free the HTTP handler while the SQL statement still occupies a connection. Retries add more of the same work. Observe server-side activity, resource release and late commits separately from caller latency.

**Verification.** Disconnect the caller or expire its deadline during a slow operation. Trace cancellation through the handler, child tasks, network calls and database driver. Verify unnecessary work stops, connections return to the pool and late completions cannot overwrite newer results. A timeout alone proves only that the caller stopped waiting.

Use a barrier to cancel in separate runs: queued for a connection, during I/O and during backoff. Record when the caller left, the worker received the signal, work stopped, the transaction ended and the connection returned. Release the barrier and advance the clock. No new attempt may start. If the effect committed before the signal arrived, reconcile it instead of reporting it cancelled.

Waiting for several calls neither limits nor stops them. In `Promise.all(ids.map(load))`, `map` has started every call before `Promise.all` gets the list. It rejects at the first failure and the other calls keep running. Promises have no cancel of their own, so give each call an abort signal and trigger it on failure. Use `Promise.allSettled` when every outcome matters.

Other languages differ. Python’s `asyncio.gather` starts any coroutines it is given. By default it also reports the first failure and leaves the rest running, while `asyncio.TaskGroup` cancels them. Go’s `errgroup` waits for every function to return. With `WithContext`, the first error cancels a shared context, so pass that context to each call.

Sending a cancel does not prove that the work stopped. PostgreSQL gives no guarantee that a cancel request has any effect. Fail one of several started calls and check on the other side what still ran.

## T08

**Preserve shared work.** Two callers can coalesce onto the same `singleflight` refresh with different deadlines. Passing the initiator’s `AbortSignal` or `context.Context` directly into the shared origin fetch causes caller 1’s disconnect or timeout to abort the fetch and fail every healthy coalesced waiter. Detach the shared fetch under its own bounded timeout and race each waiter against its own deadline. If the last waiter leaves, finishing a bounded refresh may still be valuable. An accepted export has an independent durable completion obligation.

**Verification.** Cancel the initiator (caller 1) while caller 2 is coalesced on the same refresh and verify caller 2 still completes with a valid result and `inFlight` cleans up afterward ([S03](shared-state-guide.md#s03)). When the final caller leaves, stop unnecessary work where safe. Give any deliberate background work an owner, a completion limit, monitoring and recovery rules. Reconcile effects already in flight.

## T09

**Choose retry scope.** Replaying one step with a new identity can violate the workflow's common snapshot. Replaying everything can duplicate an external effect outside rollback. Locate the boundary that can repeat coherently and identify where compensation or reconciliation is required.

**Verification.** Compare a single step, a whole transaction and resuming from a checkpoint. After a confirmed rollback, repeat dependent reads and decisions if they must share a fresh snapshot. Retry a step independently only if its inputs remain valid and replay is safe. Reconcile uncertain commits and external effects first.

## T10

**Track attempts.** One order may trigger payment and shipment. Reuse a stable identity for each effect across retries while keeping distinct attempt IDs for diagnostics. Sharing an unscoped key across both effects can suppress a legitimate step.

**Verification.** Trace the same logical operation through the caller, worker and downstream services. Keep its identity stable across retries and restarts. Use distinct attempt IDs for tracing. For each distinct side effect, verify that the receiver recognizes its own stable idempotency key on replay.

## T11

**Test deduplication.** A completed grant can be retried after an administrator revokes access. Current state alone resembles the state before the first grant. Keep the operation result through the promised replay window and define what older clients must do after expiry.

**Verification.** Lose the reply after the second of three effects, restart on a different worker, then replay. Verify all three intended effects occur once. Try concurrent retries, the same key with different input, and a genuinely new operation with identical input. Check what happens after the receiver forgets the key.

## T12

**Limit retry load.** Three layers allowing three total attempts each can call a dependency 27 times for one user action. A fourth layer makes 81. That is the ceiling when every attempt gets through, fails retryably and has time left. Synchronized backoff can reproduce the same peak. A budget across layers limits total work while jitter spreads the remaining retries.

**Verification.** Identify retryable errors, one owner for each retry policy and any hidden SDK retries. Count total downstream attempts under overload. Enforce exponential backoff with jitter, obey server-side jittered `Retry-After` hints, and cap retries with a per-client retry budget (for example, at most 10–20% extra retry volume above normal requests plus a minimal low-QPS probe floor) so 100% outage failure rates cannot trigger metastable 3×–27× amplification. Stop when the remaining deadline or service capacity makes another attempt unjustified.

Include the first attempt in every factor. Three attempts at the caller and four inside the client allow twelve destination calls. Verify permanent refusals stop, transient retries respect the remaining deadline and applicable retry hints, and concurrent clients do not all retry together.

For full jitter, draw evenly between zero and min(cap, base × 2ⁱ), with i starting at 0. Add the draw to any minimum delay the server sets. Taking the larger of the two bunches every short draw at the minimum. If the wait cannot fit the deadline, follow [T06](#t06).

Define the retry allowance: what it is a share of, who shares it, the time window, the burst and what happens at zero. Ten percent of 10,000 original calls/s is 1,000 extra attempts/s across all replicas. A percentage of each client’s own calls adds up to the same share. A fixed number per replica, such as a probe floor, grows with every replica, so count it in the total. Lower the allowance when the dependency is degraded. At zero, return the original failure instead of queueing the retry.

## T13

**Justify each test.** A test mirroring every call inside a handler can survive a missing commit while failing any harmless refactor. Identify a real defect the test would expose, such as acknowledging a job whose input disappears after restart.

**Verification.** Name the specification it defines, regression it prevents, invariant it protects, recovery it exercises or integration assumption it verifies. Identify a plausible broken implementation that would fail it. Treat mocks as a way to induce behavior.

## T14

**List valid outcomes.** Two valid replies and one valid row can still form an impossible outcome if both callers claim creation or the returned ID belongs to another tenant. Define an allowed set of joint observations before choosing the assertion.

**Verification.** Record preconditions, stimulus, interleaving, and allowed combinations of responses, durable state and effects. Reject impossible combinations even if each assertion could pass in isolation. Only pin a winner or order when required by the contract or forced by the schedule.

## T15

**Check durable effects.** A duplicate invite test that checks only the row count misses a second email. Checking only responses misses a rolled-back insert. Use one observation per promised effect and read durable state outside the writer's uncommitted transaction.

**Verification.** Check the stored values and counts, each caller's response and ID, emitted effects, unaffected neighbors and bounded completion as applicable. Inspect durable state from a fresh view. A deadline detects a hang in that run and cannot prove progress in every execution.

## T16

**Choose real boundaries.** An in-memory map cannot establish what PostgreSQL does while waiting for a conflicting insert. A fake email provider is useful when it can accept the message, record its identity, then withhold the reply to create an uncertain result.

**Verification.** Exercise real database semantics with separate connections for constraints, transactions and locks. Inject a controllable failure at the external boundary. To simulate an ambiguous result, let the fake record success before losing the reply.

## T17

**Force the race.** A sleep changes probabilities. A barrier after both absence checks forces the unsafe schedule. For a unique-index race, hold writer A open and observe B waiting before releasing A. A mutex wrapping both complete handlers would hide the race.

**Verification.** Use a barrier after both reads or hold one transaction open while a competing write starts. Observe the competing wait with a bounded helper, then release the first writer. Avoid waiting for the blocked call to finish before releasing its blocker. Clean up both transactions on failure.

## T18

**Vary the winner.** If A aborts, B should be able to become the creator. A test exercising only the committed winner misses code that treats every period of contention as durable success. Distinguish a blocked statement, a timeout and a committed conflict.

**Verification.** Force commit and rollback separately when they change what the second writer should observe. Use stress runs for exploration. Avoid relying on sleeps, high request counts or a mutex around the whole operation to reproduce a race.

Also disconnect the first writer while blocked and just after commit. Assert the permitted results, without hard-coding which client wins when order is unspecified.

## T19

**Remove redundancy.** An agent can generate dozens of malformed inputs that take the same branch and still miss a lost commit response. Group cases by distinct failure, recovery decision and observable evidence. Spend the extra test on a different risk.

**Verification.** Map each risk to existing evidence, a new test, or an explicit gap. Prefer a minimal set covering distinct failures. Parameterize equivalent cases. Remove checks tied only to internal calls unless the interaction is itself the contract. Keep each test with the owner of the contract it protects.

## T20

**Prove the test fails.** A race test can pass because the test harness accidentally serializes clients. In an isolated copy, remove the guard or replay a known failure and check that the test fails for the expected reason. Without execution, report the proposed disproof as a plan.

**Verification.** When feasible in isolation, replay the original bug or temporarily remove the protection and confirm the expected assertion fails for the intended reason. Restore the protection and rerun. Clearly distinguish this from a hypothetical mutation.

## Example of a discriminating assertion

Assume two valid creates for one empty key and a contract of 201 for creation and 409 for conflict. Expect the unordered pair [201, 409], exactly one matching committed row and the 201 response ID equal to that row's ID. Two 201s and one row reveal a response defect. If duplicates should instead return the same resource, check shared identity and the agreed status codes. Count outbound effects separately when promised.

Hold the final tests fixed while removing and restoring the implementation. Record the command and predicted assertion per case. A setup failure is no evidence. Explain any green base case as a control or improve it.
