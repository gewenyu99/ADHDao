# Failure paths and tests · Playbook

Constructive workflows for fault injection, deterministic concurrency harnesses, retry/cancellation tests and high-signal regressions backing [Failure paths and tests](tests.md) and [Failure paths and tests cases](tests-guide.md).

## Designing high-signal failure and race tests

1. **Map I/O boundaries and enumerate valid outcomes first ([T01](tests-guide.md#t01), [T13](tests-guide.md#t13), [T14](tests-guide.md#t14)):**
   - Before writing mocks, list every external read, write, send and receipt, its owner, and one failure the caller cannot distinguish from success (e.g. provider accepted work then dropped the reply).
   - Write down the exact set of **legal outcome tuples** `(client replies, durable DB rows, external side effects)` before coding the test, and assert against **all** impossible combinations plus unaffected neighboring keys ([T14](tests-guide.md#t14), [T15](tests-guide.md#t15)).
2. **Exercise all three fault timings ([T02](tests-guide.md#t02)–[T05](tests-guide.md#t05)):**
   - **Before commit / before start:** dependency rejects or crashes early; verify zero partial durable state.
   - **After partial prefix / during repair:** crash mid-batch or mid-recovery, restart using durable state only, and verify convergence without duplicates ([T05](tests-guide.md#t05)).
   - **After commit, before acknowledgement:** drop the response, replay with the same logical identity, and verify reconciliation instead of blind second execution ([T04](tests-guide.md#t04)). Also feed incomplete, stale and malformed success responses to prove boundary validation rejects false success ([T03](tests-guide.md#t03)).
3. **Replace flaky sleeps with deterministic concurrency barriers ([T16](tests-guide.md#t16)–[T18](tests-guide.md#t18)):**
   - Test locking and isolation across **independent real clients/connections** (never an in-memory mock hiding DB isolation semantics — [T16](tests-guide.md#t16)).
   - Use an explicit synchronization barrier (`CountDownLatch`, channel/Promise gate, or DB lock hold) with a bounded timeout to prove both contenders reached the exact race point, then vary whether writer 1 commits, rolls back or disconnects without asserting thread order ([T17](tests-guide.md#t17), [T18](tests-guide.md#t18)). Pair deterministic barriers with crash-after-commit / before-cache-`DEL` fault injection (with an off-relay control), `FLUSHALL` cold-cache bulkhead chaos tests and slow-origin (`> lease_ttl`) livelock tests to prove outbox/CDC recovery, write-pool isolation and lease fencing without sleeps ([S11](shared-state-guide.md#s11), [S12](shared-state-guide.md#s12), [S15](shared-state-guide.md#s15), [C36](capacity-guide.md#c36)).

## Cancellation, retry budgets and proving test value

- **Safe cancellation & shared-work detachment ([T06](tests-guide.md#t06)–[T08](tests-guide.md#t08)):** Propagate one remaining end-to-end deadline across queue waits and backoff so expired retries never fire late ([T06](tests-guide.md#t06)). Abort clients mid-write and verify borrowed connections/locks return promptly ([T07](tests-guide.md#t07)). Fail one parallel call and check which others still finish. On coalesced fetches, cancel caller 1 and verify caller 2 still completes while cancelling both cleans up in-flight state ([T08](tests-guide.md#t08)).
- **Scoped retries, attempt tracking and deduplication ([T09](tests-guide.md#t09)–[T12](tests-guide.md#t12)):** After a rollback, mutate the deciding input so retries prove they re-read fresh state ([T09](tests-guide.md#t09)). Keep one stable logical operation/idempotency key per intended effect while emitting distinct delivery/attempt IDs for tracing ([T10](tests-guide.md#t10)), and verify deduplication receipts survive lost responses, parameter changes, revocations and key expiry ([T11](tests-guide.md#t11)). Audit hidden SDK retries alongside application loops, obey server-side jittered `Retry-After` hints, enforce exponential backoff with jitter plus a shared retry budget (capping retry amplification at +10–20%), and stop immediately on permanent errors ([T12](tests-guide.md#t12)).
- **Prove every regression test catches its bug ([T19](tests-guide.md#t19), [T20](tests-guide.md#t20)):** Run the exact new test against the unfixed baseline and confirm it fails on the predicted assertion before accepting a green pass on the fix. Group tests by distinct failure mechanism to prune redundant noise without losing fault coverage.

## Prior art

- **MDN *Promise* and *Promise.all()*, ECMAScript *Promise.all*, Python *Coroutines and tasks*, Go *errgroup* and PostgreSQL *Canceling Queries in Progress*:** What each wait-all call does after the first failure, and why sending a cancel does not prove the work stopped.
- **FoundationDB — Zhou et al. (SIGMOD 2021):** *"FoundationDB: A Distributed Unbundled Transactional Key Value Store"* — deterministic simulation testing (single-threaded seeded PRNG over simulated network, disk, clocks and crashes) making complex distributed races 100% replayable.
- **Kyle Kingsbury — Jepsen:** Real-boundary distributed fault-injection harness (process pauses, network partitions, clock skew) paired with linearizability and invariant checkers over recorded histories.
- **Marc Brooker (*The Amazon Builders' Library*):** *"Timeouts, Retries, and Backoff with Jitter"* — practical guidelines for p99.9-calibrated timeouts, jittered exponential backoff and retry-storm containment.
- **Go `context.Context` & `-race` Detector:** Explicit deadline/cancellation propagation across call trees and dynamic runtime detection (ThreadSanitizer) of executed unsynchronized shared-memory accesses (paired with synchronization barriers so races actually interleave).
