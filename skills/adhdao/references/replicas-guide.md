# Replicas and live sessions · Cases

[Short checks](replicas.md) · [Playbook](replicas-playbook.md)

- [R01–R03 · Replace a process](#r01)
- [R04–R07 · Drain safely](#r04)
- [R08–R12 · Resume live edits](#r08)

## R01

**Replace a replica.** A local session map loses login state on restart. A local L1 cache rebuilt from an authority loses warmth. A process-local daily timer may send two invoices once a replica is added. Separate truly stateless services, bounded L1 caches and ephemeral stateful processes with four questions: (1) does correctness require sticky routing? (2) is durable truth lost on `SIGKILL`? (3) does adding a replica scale horizontally without new coordination or duplicate work? (4) does a write require cross-node invalidation fan-out?

**Verification.** Remove one instance without cleanup, then run two independent copies. Check acknowledged data, session continuity, scheduled jobs, local locks and deduplication. Rebuild disposable L1 caches from an authoritative source, confirm cross-node staleness stays within the field’s bound and measure the resulting origin load (see [Shared state playbook](shared-state-playbook.md)).

## R02

**Switch replicas.** A login that survives A to A but fails on A to B localizes the problem. A missing shared session, inconsistent verification configuration and an older schema can all produce the symptom. Compare lookup and validation outcomes under a controlled routing sequence.

**Verification.** Alternate requests A, B, A with the same test cookie and controlled inputs. Compare replica IDs, validation results, session lookups and configuration versions without logging credentials. A replica-specific failure still needs a cause.

## R03

**Break affinity.** Sticky routing hides dependence on one process until replacement. A few busy sockets can consume far more CPU than thousands of idle ones. Scaling out may affect only new connections, so count active work and check what can move.

**Verification.** Route a busy client to one instance, add capacity and then remove the preferred instance. Compare per-replica work and latency with connection counts. Check whether correctness survives reassignment and whether queued work can use new capacity.

## R04

**Match health probes.** A slow startup needs time. A process unable to serve needs traffic withdrawn when that improves outcomes. A deadlocked process can benefit from restart. Restarting every healthy replica because a shared database is slow creates extra work exactly when capacity is scarce.

**Verification.** Give initialization its measured time budget. Withdraw an unready instance from new traffic. Restart for a failure that replacement can repair. Test a slow boot, temporary dependency loss and a local deadlock separately.

## R05

**Test restart load.** Simultaneous reconnects, pool warmup and probes compete with user traffic. A brief database slowdown can persist after the initial fault clears. Bound concurrent recovery, back off with jitter, and compare useful request completions during the recovery period.

**Verification.** Slow a shared dependency across replicas, then restore it. Measure restarts, reconnects, cache misses, pool acquisition and recovery time. Ensure synchronized recovery cannot keep the dependency saturated. Check which routes can still serve useful responses.

## R06

**Budget overlap.** Running eight old and four new replicas can briefly require twelve pools even though only eight replicas serve traffic in steady state. Cold replacements can also multiply cache misses. A rollout budget must cover connections, CPU and the slowest warmup.

**Verification.** Count ready capacity during a rollout or failure, including a further loss when redundancy requires it. Warm replacements before withdrawal. Check downstream capacity during overlap and the effect of cold caches when traffic shifts.

## R07

**Race shutdown.** Removing a replica from service discovery takes time to reach every router. Requests can still arrive as the process exits. Acknowledged work needs a durable owner, and an interrupted client needs an unambiguous resume or replay path even after a forced kill.

**Verification.** Send requests while withdrawal propagates. Stop new assignments, bound the drain and observe what finishes, retries or resumes. Kill the process halfway through and verify correctness without relying on cleanup hooks.

## R08

**Locate socket ownership.** A reverse proxy can route new connections without moving the established stream. A gateway owning the client connection can route subsequent messages elsewhere if session state and ordering survive. Losing the gateway itself still exercises reconnect and replay.

**Verification.** Distinguish a proxy that forwards an established connection from a gateway that can reassign application messages. Replace the socket owner itself. Test planned and abrupt disconnects, stagger reconnects and measure the burst of catch-up reads.

## R09

**Identify durable edits.** Losing a cursor position may be acceptable while losing a saved edit is not. Writing two caches independently creates a split result when one write fails. A durable ordered log can define the committed history and support rebuilding disposable views.

**Verification.** Separate transient presence from committed edits. Compare the actual failure guarantee with the acknowledgement. Evict caches and kill a writer before and after persistence. For dual writes, fail each destination independently and prove which log governs recovery.

## R10

**Track contiguous progress.** A client can receive acknowledgement for its edit at position 43 while still missing another user's edit at 42. Advancing its resume cursor to 43 loses the gap. Remember the acknowledged edit ID separately until all positions through 43 have been applied.

**Verification.** Resend a pending edit after losing its acknowledgement. Enforce a scoped unique edit ID atomically with the durable append, returning the original position for a matching retry. Reconcile optimistic changes once. An acknowledgement alone cannot advance a cursor past missing collaborator edits.

## R11

**Bridge replay and live.** Fetching history and then subscribing leaves a gap for edits between those actions. Subscribe with buffering before catch-up or use a replayable stream with a shared boundary. Deduplicate the overlap and detect any unresolved position before declaring the client current.

**Verification.** Track the last contiguous applied position against a per-document commit order. Insert an edit exactly during handoff. Test duplicates, missing notifications, out-of-order delivery and a second disconnect. Verify the recovered canvas equals the authoritative result.

## R12

**Resume after compaction.** Compacting the log through position 90 makes replay from 61 impossible without a snapshot. An unacknowledged edit may already be in that snapshot. If compaction also removed its identity, resending it can duplicate work even though the canvas first looked correct.

**Verification.** Label each snapshot with the last edit included. Resume older clients from a verified snapshot and later edits. Preserve duplicate detection across the supported retry window even when old log entries disappear. Test a pending edit already incorporated in a snapshot.
