# Delivery and recovery · Cases

[Short checks](delivery.md) · [Playbook](delivery-playbook.md)

- [L01–L03 · Leases and redelivery](#l01)
- [L04–L07 · Outbox and reconciliation](#l04)
- [L08–L09 · Stream recovery](#l08)
- [L10–L11 · Attempt identity](#l10)
- [L12–L14 · Watch the outbox](#l12)
- [L15 · Renew a lease](#l15)
- [L16 · Return failed work](#l16)

## L01

**Resume an expired owner.** A worker can still hold a live connection after losing ownership. Checking a lease before a slow call leaves a gap at publication.

**Verification.** Record operation, delivery and attempt IDs. Advance a controlled clock. Try A’s late write and acknowledgement after B commits. Require the destination to reject stale authority and count external effects separately. Check an unrelated job still finishes. Use fenced heartbeats for long-running job leases, not short cache filling leases whose origin timeout must stay strictly below the lease TTL ([S15](shared-state-guide.md#s15)).

## L02

**Crash around acknowledgement.** Acknowledging first hides an unfinished job. Committing first invites redelivery. A queue with no pending messages is consistent with both success and loss.

**Verification.** Restart with only durable state at each boundary. Join accepted IDs with receipts and destination effects. Retry the same job. Save its receipt in the same transaction as a local effect, and apply the effect only if the receipt is new ([D10](relational-design-guide.md#d10)). Assert no missing job, extra effect or unbounded pending item.

## L03

**Quarantine a poison job.** A malformed message can pin a partition. Moving it aside without a record can also break order for dependent work.

**Verification.** Place dependent and independent successors behind the failure. Verify quarantine reason, owner, alert and ordering policy. Repair the input in a fixture and replay twice. Check the promised effects and drain time.

## L04

**Stop the relay.** A callback after commit can disappear with the process. A callback before commit can publish a change that later rolls back.

**Verification.** Remove the caller. Inspect local rows and pending events. Restart the relay, drop its publish acknowledgement and redeliver. Verify one permitted destination effect and an alert for the oldest stranded event.

Test the relay you run. A polling relay marks a row published after the broker confirms it. Marking it earlier loses the event in a crash. A change data capture (CDC) relay reads the database log and may never mark the row. Its progress is a saved log position. Crash it on both sides of saving that position, and check that the database still holds the log it needs.

## L05

**Reorder deltas.** A complete balance at version 3 can replace an older balance. An increment at 3 says nothing about the amount at 2. Timestamp-based last-write wins loses money in the second case.

**Verification.** Start at 10, add 4 at 2 and subtract 1 at 3. Replay 3, 3, 2. Confirm 13, with no durable progress past a gap. Repeat using a complete snapshot of 13 at 3. Never add the older delta on top. Then run two relays on one key and let version 3 reach the broker before version 2. The broker keeps the order it received, so the consumer must still catch the gap.

## L06

**Reconcile effect IDs.** Accepted A, B, C and delivered A, A, C both count to three. A healthy queue can be empty after a dropped handoff.

**Verification.** Fix a closed interval and the allowed delay. Compare multiplicities per destination. Classify missing, duplicate, late and uncertain separately. Crash after the first repair, then rerun twice. Check cleanup retains outstanding obligations and a completed repair adds nothing.

## L07

**Outlive provider deduplication.** A job may retry for seven days while its destination remembers requests for one day. A stable local job ID cannot extend that window.

**Verification.** Compare the oldest delayed replay with documented retention. Use a test double that forgets the key. Verify the original parameters and a durable status lookup. If certainty is impossible, require a named owner and explicit loss-versus-duplicate decision.

Count time spent in a dead-letter queue. Your own receipts expire too ([D13](relational-design-guide.md#d13)), so keep them longer than the oldest replay you allow.

## L08

**Reassign a partial batch.** The consumer may have fetched through 50. Its highest completed item and safe resume boundary are different. Another partition may be fully caught up.

**Verification.** Save fetched, applied and durable resume positions per group and partition. Crash before and after recording each. Check 42 is applied, 43 is safe to repeat, and progress on unrelated partitions survives.

## L09

**Rebuild one subscriber.** Two workers dividing a queue and two subscribers that each owe a different effect need different progress records. Restoring a view can accidentally trigger a live side effect.

**Verification.** Send one event to competing workers and independent consumers. Reset only the view’s position in isolation. Compare rebuilt rows with an authoritative snapshot and check external delivery counts. Test a gap beyond retention and verify the fallback snapshot boundary.

## L10

**Reclaim the same job.** Checking the worker’s name rejects B’s stale result but accepts A’s, because A owns the job again. Threads sharing one name can cause this. So can a single-threaded worker whose earlier request timed out and is still waiting at the server.

**Verification.** Increment an attempt number in the same write that claims the job and return it. Require that number for every renewal and completion, inside the write itself. Replay attempt 1 while attempt 3 is active and check zero rows change. Then complete attempt 3.

Test a completion that starts before expiry and waits on a row lock until after it. In PostgreSQL now() is fixed when the transaction starts, so it accepts the expired lease. Using clock_timestamp() in that same statement can still pass, because the check may run before the wait. Lock the row first, then compare with clock_timestamp() in the next statement. Reserve heartbeated attempt leases for long-running jobs; keep cache filling leases short with `db_query_timeout < lease_ttl` ([S15](shared-state-guide.md#s15)).

## L11

**Overwrite the output.** The database refuses the stale completion, so [L01](#l01) passes. The worker had already replaced the shared file. The job record looks right while the customer downloads the wrong result.

**Verification.** Give each attempt its own output path and publish by saving that path in the guarded completion. Resume a stale upload after publication. Compare the published file’s hash before and after.

Run cleanup between an upload and its completion. It must spare the published file and any attempt that can still complete. Delete only output from attempts that have lost the job.

## L12

**Find one stuck event.** One event can wait for hours while thousands of newer ones publish. Throughput, pending count and time since the last publish all look healthy. A query that counts only unclaimed rows also misses an event held by a stuck worker.

**Verification.** Set a publication deadline that leaves time for the consumers. Strand one event among healthy traffic and time the alert. Repeat with a claimed event and one waiting to retry. A retry must not reset the age. Then stop all input and check that silence is not read as health.

For a polling relay, measure the age of the oldest row the broker has not confirmed. A CDC relay may never mark rows, so that query proves nothing. Measure the delay from commit to broker for a known event, and check that the saved log position moves. An idle source and a dead connector can both look still. Send a probe event to tell them apart.

## L13

**Stop one consumer.** The broker confirmed every event and analytics is current. No invitation went out because the email consumer stopped. Lag measured at the relay or averaged across consumers hides it.

**Verification.** Give each required effect its own progress record ([L09](#l09)), deadline and alert. Stop one consumer. Its alert must fire while the others stay quiet.

Take a closed set of changes old enough to be due. Compare the expected effects with the receipts of each consumer ([L06](#l06)). Include a change whose outbox row is missing, so the source check is tested too. Before sending a late effect, check that it is still wanted. An invitation may have been revoked.

## L14

**Fill the outbox.** During a broker outage the API keeps accepting work and the outbox grows until the primary database runs out of space. Published rows that nobody deletes can do the same with nothing pending.

**Verification.** Block the broker at a representative write rate. Compare the time to fill the disk with the time to notice and repair ([C16](capacity-guide.md#c16)). Check that the alert and the intake limit act first. Accepted events must survive.

Polling keeps rows in the table. With CDC, check how the database keeps its log. A PostgreSQL replication slot holds the log until the connector confirms it, and by default nothing caps the size. It can grow while a healthy connector sees no changes of its own, so send a periodic heartbeat. MySQL usually deletes its log after a set time, even if the connector has not read it. Track the table size, the log size and the time left before deletion. If the log is gone, rebuild the missing events from the tables ([S29](shared-state-guide.md#s29)). Delete only confirmed rows that are past the replay and audit window, in small batches. Drain under [L16](#l16).

## L15

**Bound the heartbeat.** A heartbeat on its own timer keeps extending the lease while the handler hangs. No other worker gets the job and nothing looks expired. A heartbeat that runs too close to expiry has the opposite fault. One slow renewal lets a second worker start.

**Verification.** Hang the handler with the heartbeat running. Tie renewal to progress or cap the total hold time. Check that the job is released and its owner alerted. Leave room before expiry for a slow renewal and a retry. Check the broker’s own limit too. Some cap total hold time however often you renew.

Delay one renewal, then refuse it. The worker must start no new effect. Its late writes must fail the attempt check ([L10](#l10)).

## L16

**Redrive in steps.** Returning every dead letter at once can overload a dependency that has just recovered. Some messages may have taken effect before they failed. An empty dead-letter queue proves only that the messages left. They may have expired.

**Verification.** Fix the cause first. Settle uncertain effects ([T04](tests-guide.md#t04)), keep the original operation ID and check that its receipt still exists ([L07](#l07)). A correction that changes the intent needs a new operation linked to the old one.

Return a small sample under a rate cap. Crash the redrive after its first effect and restart from saved progress ([T05](tests-guide.md#t05)). Pause if the same failure returns or new work slows. Account for every ID as done, refused or assigned to an owner.

Estimate the time first. With 200,000 waiting, capacity for 10,000 per second and 8,000 new per second, using all the spare capacity takes 100 seconds. A cap of 1,000 per second takes 200 ([C17](capacity-guide.md#c17)).
