# Concurrency and guarantees · Cases

[Short checks](guarantees.md) · [Playbook](guarantees-playbook.md)

- [G01–G04 · Define success](#g01)
- [G05–G08 · Specify completion](#g05)
- [G09–G11 · Coordinate writers](#g09)
- [G12–G14 · Choose a transaction guard](#g12)
- [G15–G17 · Coordinate external effects](#g15)
- [G18–G20 · Publish safely](#g18)
- [G21–G26 · Migrate live](#g21)
- [G27 · Choose a store](#g27)
- [G28–G33 · Order by key](#g28)
- [G34 · Follow each handoff](#g34)

## G01

**Name the harm.** Start from what a customer could lose. “Prevent duplicates” leaves the scope open. Two pending links might let two people accept a single entitlement. If the actual harm is a second charge, enforcing one link still leaves payment retries exposed.

**Verification.** Name the actor, action and unacceptable outcome. Translate it into a falsifiable rule. Identify who can perform the operation and whose data it can affect.

## G02

**Scope uniqueness.** The same address can belong to two organizations, and a revoked invitation can legitimately be replaced. An overly broad key blocks valid work. A key that includes a random attempt ID never detects two distinct attempts at the same business action.

**Verification.** Choose the smallest business key and lifecycle state that identify a conflict. Check tenant or team scope, missing values, normalization and reuse after revocation. Try one legitimate near-duplicate to catch overrestriction.

## G03

**Enforce tenant boundaries.** A team from another organization can exist alongside a perfectly valid organization ID. Separate foreign keys accept the pair. Enforcing the pair protects stored relationships even when a bulk loader bypasses the application. An authorized actor still needs permission to operate on that pair.

**Verification.** Try two individually valid IDs from different tenants. Derive the parent from a globally unique child when possible. If storing both, consider a composite foreign key to a unique parent pair. Check nullability, cross-tenant rejection and valid inserts. Test caller permissions separately.

Try each nullable half of the pair. If a missing component bypasses the relationship check, require complete pairs or reject partial input explicitly.

## G04

**Trace scope changes.** An old organization-wide lookup might return the first team's invitation for a request in the second team. Dropping the old uniqueness rule alone makes that ambiguous lookup newly dangerous. Trace acceptance, resend, revocation and audit paths as well as creation.

**Verification.** When teams can invite independently, verify the team belongs to the organization and the caller may invite to that team. Align the pending key, lookups and conflict handling. Replace any obsolete broader constraint. Test that a second team succeeds, a same-team duplicate conflicts or reuses the invite, and an unauthorized team gets no write.

Repeat the old organization-only cache lookup, deduplication key and delayed job. Compare the team in the emitted message with the chosen record.

## G05

**Separate milestones.** An invitation can be usable while its email is delayed. The provider may accept a message that later bounces, or an inbox may filter it. A user-visible status that claims delivery on provider acceptance can cause support to investigate the wrong system.

**Verification.** Specify what is durable at success, what can happen later, by when, and who controls it. Distinguish saved intent, provider acceptance, delivery and user visibility. Use 202 for accepted work still outstanding when appropriate. A 204 only describes success with no response content.

## G06

**Identify retries.** Creating a membership and later changing its role have different permission and audit consequences. Blindly updating on conflict lets an old creation request reset a subsequent promotion. Compare the desired final state and the historical attribution independently.

**Verification.** Define the outcome of duplicate requests and conflicting payloads. Decide whether order matters. Check that a caller can tell whether a new resource was created or an existing one was reused, when the contract requires it.

## G07

**Prove progress.** A permanently locked job never sends a duplicate. It also never completes. Make the safety proof and the progress assumptions explicit, including which dependency must recover and when an operator must take over.

**Verification.** Write what must never happen and what must eventually happen under stated recovery assumptions. Look for solutions that preserve uniqueness by blocking everyone indefinitely.

## G08

**Justify infrastructure.** Serializing all work behind one worker reduces overlap at the cost of unrelated callers waiting and a new restart boundary. A constraint can protect a local write directly. Add buffering when arrival bursts, latency or a downstream rate limit actually require it.

**Verification.** Trace the shortest design that meets the promise. For each extra queue, lock or worker identify the requirement, the new failure mode and the cost of contention.

## G09

**Race two writers.** Two transactions can both observe an empty result before either writes. The time gap can be tiny. A transaction groups each writer's changes while the isolation level governs what competing writers can observe. A local process lock leaves other processes free to race.

**Verification.** Schedule two independent clients so both can observe absence. Identify the operation that decides who wins across processes, including scripts, retries and alternate endpoints.

## G10

**Enforce uniqueness.** A constraint moves the decision to the place that sees every write. Limiting it to active rows lets the system preserve history. Nullable key parts or inconsistent normalization can defeat the intended scope, and old duplicates can prevent the index from being built.

**Verification.** If expressible, prefer a database constraint or unique index over a prior lookup. Check existing duplicates before migration and verify the deployed definition. For one pending invitation per organization and address, consider a unique index on non-null organization and normalized address restricted to pending rows.

## G11

**Handle conflicts.** In PostgreSQL a competing insert may wait for the first transaction. If it commits, a targeted DO NOTHING skips the row and RETURNING yields nothing. If it rolls back, the waiter can insert. At READ COMMITTED a new statement obtains a fresh snapshot. A same-statement lookup can miss the winner.

**Verification.** Exercise a committed winner and a rolled-back first writer. Map only the intended collision to the duplicate response. Check the empty result of a skipped insert and propagate unrelated errors. Confirm the chosen isolation level allows the follow-up read or provide a retry.

## G12

**Choose a lock target.** To cap active memberships at ten, two writers can each count nine and add one. Lock a stable organization before counting if every writer follows that protocol. A lock on rows returned by a query leaves an empty set unprotected. A heavy tenant may serialize every grant.

**Verification.** When a constraint cannot express the rule, check what all writers can lock before reading. A PostgreSQL row lock on an empty result protects no missing row. Compare an existing parent row with a transaction-scoped advisory key shared by all writers. Verify key normalization, scope, contention and consistent lock order. Lock two rows in opposite orders. The aborted transaction must retry from a fresh read.

## G13

**Trace lock lifetime.** A pool may send a check and its write over different connections. A transaction lock held on the first does little for a second transaction that commits independently. A session lock can even outlive the caller and surprise the next borrower.

**Verification.** Acquire before checking and keep the protected read and write on the same transaction and connection. Confirm visibility after waiting and release after commit, rollback or disconnect. Check cleanup on exceptions and bound waits.

## G14

**Test rollback.** A callback that returns an error object can resolve successfully and commit a partial update. Throw or explicitly abort when changes must roll back. Translate the failure at the API boundary. If the commit reply disappears, consult durable operation history before assuming rollback.

**Verification.** Verify that all intended writes use the transaction handle. Check how the transaction wrapper treats thrown errors, caught exceptions and returned failure values. Force a failure after the first write and inspect committed state from another connection.

## G15

**Separate external sends.** Email cannot be recalled by a database rollback. Committing the row first and then crashing can lose the send entirely. Persisting the row and an outbox record together closes that gap. A relay still needs a replay policy for a lost provider acknowledgement.

**Verification.** Trace a successful external send followed by a failed commit. Identify any irreversible effect with no backing row. If the effect must follow a commit reliably, check whether the database can persist the intent with the change and a worker can safely retry it.

A create that returns the existing row on retry can skip a notice that was never recorded. Write the event in the same transaction as the change that owes it. Fail the event insert and check that the change rolls back. Lose the reply after commit, retry the create and expect one event. An intentional resend needs its own ID.

## G16

**Limit lock time.** A provider stall can occupy a scarce connection while a lock queues unrelated requests behind one slow call. Watch lock waiters and pool checkout delays together. If a decision must survive a remote wait, reserve it durably and revalidate before publication.

**Verification.** For each remote call inside a transaction, stall the dependency and identify held locks, occupied connections and blocked callers. Move avoidable waits outside the transaction and verify cleanup under timeout.

## G17

**Replay after a crash.** A worker can send an email and die before acknowledging the job. Its replacement sees an unfinished job in both the sent and unsent histories. A stable provider operation ID or status lookup can distinguish them. Otherwise explicitly weigh duplicate delivery against loss.

**Verification.** Stop a worker after each durable effect and before acknowledgement. Replay the same logical operation. Verify one allowed business effect at each boundary, including outbound messages. A single worker can reprocess a job. One database row alone says nothing about how many messages went out.

## G18

**Publish by version.** Flipping a flag in three stores creates three visibility points. A directory reader can combine new group membership with old entitlements. Publish one validated version, keep older versions available for pinned readers, and reject an old publisher attempting to move the pointer backward.

**Verification.** When readers need one coherent snapshot, stage an immutable version, verify each required component and conditionally advance an authoritative pointer. Have each operation pin a version. Crash just before and after publication and verify no mixed reads or stale rollback.

## G19

**Bound stale access.** A consistent snapshot can still grant a departed employee access. Define whether an urgent denial must take effect independently of a slow directory import. Include existing sessions, cached decisions and direct service access in the allowed propagation period.

**Verification.** Test what an existing session can still do while an update is pending or a cache is stale. Give urgent revocations an explicit enforcement deadline and a safe fallback if publication stalls.

## G20

**Reject stale writers.** A stalled refresher can resume after a new owner has published. Enforce a monotonically increasing ownership token at the destination to reject obsolete writers. Compare source revisions separately when available. A later fetch can come from an older upstream replica.

**Verification.** Delay an older response past a newer write. Atomically compare authoritative source versions if available. Test a paused owner resuming after lease expiry. A newer owner alone cannot establish that a quote is fresher.

## G21

**Map write authority.** Two independent primaries can each pass their local uniqueness test before replication catches up. A merge may remove the duplicate row after two emails have gone out. A global promise needs an authority or coordination before the irreversible effect.

**Verification.** List regions, versions, background workers, queued retries and failover targets. Locate the authority for each business key. With independent writers, race the same key across regions during replication lag and verify the coordination, geo-pinned regional authority ([S31](shared-state-guide.md#s31)) or reconciliation policy satisfies the promise.

## G22

**Preserve old invites.** An old organization-wide invitation carries no team choice. Guessing a team during migration can grant unintended access. Preserve the original semantics explicitly or require a fresh authorized decision. Keep retries from silently changing the scope of the original action.

**Verification.** Determine what old rows and outstanding links still authorize. Keep legacy scope explicit when a new field cannot be inferred. Exercise one old link and one new link after each transition. Revisit caches and deduplication keys too.

## G23

**Expand the schema.** A sleeping worker, an old build on a failover target or an unprocessed message may still emit the old shape. A successful migration on the primary proves little about those readers. Establish which deployed versions can read and write both representations.

**Verification.** Rehearse schema changes with realistic traffic, bounded lock waits and an abort plan. Add compatible storage and safeguards. Ship readers that understand both formats while writers still emit the old one. Prove readiness in every reachable region and worker before enabling new writes.

## G24

**Stress the backfill.** A backfill can read revision 4, pause while a live update writes revision 5, then overwrite the newer value. Use conditional updates or a fresh authoritative read at write time. Watermarks show traversal progress. Independent comparisons show correctness.

**Verification.** If historical conversion is needed, make batches restartable and throttled. Race a live edit against a stale batch and ensure the newer value survives. Reconcile mismatches and watch lag, locks, error rates and latency against explicit pause thresholds.

Interrupt one half of a dual write. Restart both paths. Reconcile by source version across a full cycle of the slowest writer. Set pause limits on lock waits, lag, errors and latency before resuming.

## G25

**Test rollback.** The hardest rollback happens after real customers create data that earlier binaries cannot represent. Stopping new writes limits exposure while existing data still needs a compatible reader. Preserve a safe serving version and a recovery path for already committed effects.

**Verification.** Identify the first write the old code cannot safely interpret. Enable it for a small cohort, force failover, disable new creation and verify existing records remain usable on the designated fallback version. A flag cannot undo committed data.

## G26

**Retire old constraints.** Removing an old unique index too early opens a duplicate window. Leaving it indefinitely blocks valid new operations. Inventory conflict targets and long-lived clients because a write can still name a constraint after the main application stops depending on it.

**Verification.** Replace a restrictive index only after replacement protections cover each scope and old queries no longer depend on it. Remove legacy readers and storage only after checking live usage, old jobs, outstanding tokens and the rollback window.

## G27

**Verify capabilities.** A work queue suits a task claimed by one worker. A retained log suits independent subscribers that replay history. Compare actual ordering, recovery window, throughput and operator cost. A technology name alone never establishes the required configuration or client behavior.

**Verification.** Compare a familiar default with a credible alternative against the same guarantees, load, cost and operational burden. State what would change the choice. Before building custom behavior, verify native support and limits for the deployed service, version and client in official documentation.

Draw the key operations for create, reverse lookup, listing and revoke on each candidate store. Include new queries, migration and on-call burden. Verify required semantics for the deployed version before recommending a switch.

## G28

**Parallelize independent keys.** Two grants in different organizations may proceed independently unless they compete for a global quota. A global mutex gives correct single-key results while quietly destroying throughput. Use a blocked key beside a healthy key to expose accidental serialization.

**Verification.** List which actions may run concurrently without changing results or observable effects. Run unrelated keys together and confirm they make progress.

## G29

**Locate conflicts.** Applying a promotion and a removal in opposite orders can produce different permissions. Decide which outcome the business permits. Arrival time can differ from the order of authoritative changes, especially when one update is retried.

**Verification.** Reverse the order of two competing operations. If the result changes, identify the business rule that decides the winner and where it is enforced.

## G30

**Define ordering.** In a conventional partition-assigned stream group, workers divide partitions while separate groups can consume the same event. Dispatching events in order still allows a slow handler to commit after its successor. Protect the actual state transition and advance progress only across completed work.

**Verification.** Determine which workers share work and which subscribers each require a copy. Check record claims versus partition assignment, the smallest required ordering key, and the point at which progress is saved. Delay an earlier handler and check whether later effects can overtake it.

## G31

**Stress hot keys.** A single tenant can overload one ordered lane while fleet utilization looks low. New consumers may sit idle. Splitting by a narrower key helps only when the required ordering still holds. Measure the busiest partition before making that trade.

**Verification.** Compare per-partition arrivals with processing capacity. Check whether additional workers can actually share a saturated partition before recommending more consumers.

## G32

**Trace multi-key writes.** A stream transaction may commit output records and offsets while a separate billing service has already applied a charge. A retry can therefore repeat only the external part. List the committed facts in each store and how they will be reconciled.

**Verification.** Interrupt a multi-key operation after the first effect. Inspect partial state, replay and recovery, including external writes beyond the stream's transaction boundary.

## G33

**Relax ordering.** Adding three and adding five yields the same sum in either order. Replaying the five yields the wrong total. Conversely, assigning a fixed status twice is harmless until a newer status intervenes. Check these properties independently before relaxing coordination.

**Verification.** Try an operation whose result is independent of order. Test duplicate execution separately. Two increments can commute while repeating one still overcounts.

## G34

**Trace every handoff.** Each component can be correct while the chain loses work. A broker keeps events for seven days and the receiver remembers request IDs for one. After a two-day outage the event is still readable. Resending one whose first reply was lost can repeat its effect.

**Verification.** Walk from the first acknowledgement to the final effect. At each step record what the acknowledgement proves under the deployed settings, which copy is authoritative, who can continue without the caller and what would show a missing or repeated effect. Label settings you have not checked.

Add up detection, outage and catch-up time. Compare the total with the shortest of retention, key expiry and receipt lifetime ([C38](capacity-guide.md#c38), [L07](delivery-guide.md#l07)). Name who rebuilds or reconciles after that limit.

Interrupt before the effect, after it with the reply lost and during repair. Repeat on each side of the shortest limit and after a failover or rollback. Every operation must end in one effect, an explicit failure or an open case with an owner ([G07](#g07)).
