# Failure paths and tests

Open an ID for the case and verification steps.

## Inject I/O faults

Use when an operation can fail before, during or after a side effect. Skip pure computation with no shared state.

**Trade-off.** A local timeout can hide a remote success. A blind retry can duplicate it.

- [ ] [T01 · List I/O boundaries](tests-guide.md#t01) — For each read, write, send and receipt, identify its owner and one failure the local handler cannot see.
- [ ] [T02 · Vary fault timing](tests-guide.md#t02) — Refuse before starting, stop after a prefix and drop a committed reply. Compare caller knowledge with durable state.
- [ ] [T03 · Reorder results](tests-guide.md#t03) — Deliver incomplete, stale and malformed success responses. Find where validation prevents a false success.
- [ ] [T04 · Check before retrying](tests-guide.md#t04) — Reject one request and lose another’s reply. Stop the first. Settle the second before any repeat, or report it as unknown.

## Restart a repair

Use when work can fail again while recovering. Skip failures with no outstanding obligation.

**Trade-off.** Frequent checkpoints bound replay but add writes.

- [ ] [T05 · Break recovery](tests-guide.md#t05) — Crash recovery after its first write. Restart with durable evidence only. Bound retries and identify the escalation owner.

## Cancel safely

Use when callers can leave or deadlines cross service boundaries. Skip completed work with no pending resource or effect.

**Trade-off.** Cancellation saves resources but can abandon work owed to another caller.

- [ ] [T06 · Share one deadline](tests-guide.md#t06) — Spend time in a queue and backoff. A new attempt must fit the remaining deadline including cleanup and response.
- [ ] [T07 · Find orphaned work](tests-guide.md#t07) — Disconnect while queued, mid-write and in backoff. Fail one of several parallel calls. Track child work, late commits and time until all borrowed resources return.
- [ ] [T08 · Preserve shared work](tests-guide.md#t08) — Detach one waiter from a shared fetch. The other still completes. Remove both and check cleanup or durable ownership.

## Bound retries

Use when requests repeat across layers or resume from checkpoints. Skip pure repeatable reads with unchanged retry behavior.

**Trade-off.** Retrying one step saves work only while the decision that selected it still holds.

- [ ] [T09 · Choose retry scope](tests-guide.md#t09) — After rollback change the deciding input. The retry must repeat the read and choose again.
- [ ] [T10 · Track attempts](tests-guide.md#t10) — Send one operation with two delivery IDs, then two real operations for one parent. Check effect counts and distinct traces.
- [ ] [T11 · Test deduplication](tests-guide.md#t11) — Lose the second of three receipts. Restart elsewhere. Count each effect once. Repeat with changed parameters and an expired key.
- [ ] [T12 · Limit retry load](tests-guide.md#t12) — Multiply attempts including hidden SDK retries. Compare with a failure trace. Check retry spread, one fleet-wide cap and permanent errors.

## Prove test value

Use when a fix, guarantee or test plan needs independent evidence. Skip unchanged cases already proved at the same boundary.

**Trade-off.** A cheap mock is useful only if the production failure can reach it.

- [ ] [T13 · Justify each test](tests-guide.md#t13) — Name the production defect, trigger and failing assertion. Show why current tests would miss it.
- [ ] [T14 · List valid outcomes](tests-guide.md#t14) — Write the allowed combinations of replies, rows and effects before racing callers. Reject every impossible combination.
- [ ] [T15 · Check durable effects](tests-guide.md#t15) — Join each response ID to a fresh read and its downstream effects. Check a neighboring key stays untouched and waiters finish.

## Control a race

Use when two writers can act on the same decision. Skip deterministic single-writer cases.

**Trade-off.** Random stress explores schedules. A barrier can reproduce one precise failure.

- [ ] [T16 · Choose real boundaries](tests-guide.md#t16) — Test lock behavior with independent database clients. Inject faults only beyond the boundary being proved.
- [ ] [T17 · Force the race](tests-guide.md#t17) — Prove both contenders reached the race. Bound the wait, release the winner before awaiting the loser and clean up on failure.
- [ ] [T18 · Vary the winner](tests-guide.md#t18) — Force the first writer to commit, abort and disconnect. Check the allowed outcomes without relying on thread order.

## Evaluate regressions

Use when new tests claim to catch a specific bug. Skip unrelated fixtures with no changed assertion or claim.

**Trade-off.** Removing duplicate cases saves time but may erase distinct failure mechanisms.

- [ ] [T19 · Remove redundancy](tests-guide.md#t19) — Group tests by the incorrect outcome they reject. Drop duplicates only if distinct failure mechanisms stay covered.
- [ ] [T20 · Prove the test fails](tests-guide.md#t20) — Run the same final tests on the base and fix. Match the failure to the predicted assertion. Explain cases green on both.
