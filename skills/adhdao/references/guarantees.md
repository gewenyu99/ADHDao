# Concurrency and guarantees

Open an ID for the case and verification steps.

## Define success

Use when a caller gains a new promise or the scope of a key changes. Skip labels with unchanged semantics.

**Trade-off.** A narrow uniqueness rule preserves legitimate repeats but must still reject real duplicates.

- [ ] [G01 · Name the harm](guarantees-guide.md#g01) — Name one forbidden outcome per actor and key. Turn it into an assertion a failing run could violate.
- [ ] [G02 · Scope uniqueness](guarantees-guide.md#g02) — Try two pending invites that must collide and a third in another team that must coexist. Repeat after expiry.
- [ ] [G03 · Enforce tenant boundaries](guarantees-guide.md#g03) — Pair a valid child with the wrong tenant. Try a composite key with one null component. Check database rejection and caller permission independently.
- [ ] [G04 · Trace scope changes](guarantees-guide.md#g04) — Create the same invite in two teams. Read, resend and revoke one. The other team’s links, jobs and cache stay intact.

## Specify completion

Use when a saved change triggers a later effect. Skip local results with no remaining obligation.

**Trade-off.** A synchronous result is simpler for the caller and must survive the slowest dependency.

- [ ] [G05 · Separate milestones](guarantees-guide.md#g05) — Stall email dispatch after saving an invite. The reply must identify the saved record without claiming delivery.
- [ ] [G06 · Identify retries](guarantees-guide.md#g06) — Retry a create after promotion. Preserve the newer role and original audit fields. Distinguish a conflicting request.
- [ ] [G07 · Prove progress](guarantees-guide.md#g07) — Stop the only worker. Require both a bound on duplicates and a deadline or named escalation for unfinished work.
- [ ] [G08 · Justify infrastructure](guarantees-guide.md#g08) — Remove one queue, lock or worker. Show the first broken guarantee or measure the contention saved.

## Coordinate writers

Use when multiple writers, jobs or retries can change the same fact. Skip independent reads.

**Trade-off.** A database rule protects every writer but can make partial migrations harder.

- [ ] [G09 · Race two writers](guarantees-guide.md#g09) — Pause both clients after an empty read. Release them together. Identify the shared operation that selects a winner.
- [ ] [G10 · Enforce uniqueness](guarantees-guide.md#g10) — Insert duplicate active rows through a second writer. Check the deployed constraint rejects them and allows eligible replacements.
- [ ] [G11 · Handle conflicts](guarantees-guide.md#g11) — Force the intended conflict and an unrelated failure. Verify the loser reads the winning ID and only the collision maps to a duplicate.

## Choose a transaction guard

Use when several writes or a missing row must share a decision. Skip independent atomic inserts whose constraints already express the whole rule.

**Trade-off.** A shared parent lock covers an empty child set and can serialize competing updates.

- [ ] [G12 · Choose a lock target](guarantees-guide.md#g12) — Start with no matching row. Verify all writers acquire the same existing guard before counting or creating.
- [ ] [G13 · Trace lock lifetime](guarantees-guide.md#g13) — Trace the connection through lock, read and write. Commit, abort and disconnect separately. Check waiter release and unrelated progress.
- [ ] [G14 · Test rollback](guarantees-guide.md#g14) — Throw, catch and return an error after the first write in separate runs. From a fresh connection check which writes survived.

## Coordinate external effects

Use when a transaction calls another service or owns a later send. Skip changes entirely inside one verified local commit.

**Trade-off.** Keeping a transaction open costs capacity and cannot recall a completed remote effect.

- [ ] [G15 · Separate external sends](guarantees-guide.md#g15) — Fail local commit after an external send. Then crash after commit before dispatch. Account for orphan and missing sends separately.
- [ ] [G16 · Limit lock time](guarantees-guide.md#g16) — Stall the provider in a transaction. Measure lock waits and borrowed connections. Verify timeout frees both.
- [ ] [G17 · Replay after a crash](guarantees-guide.md#g17) — Kill the worker after provider acceptance. Restart without the original caller. Count real sends under the same operation ID.

## Publish safely

Use when multiple copies must agree or stale writers can return. Skip a single immutable value.

**Trade-off.** Publishing one version simplifies readers but requires retaining previous versions until readers finish.

- [ ] [G18 · Publish by version](guarantees-guide.md#g18) — Crash on both sides of the pointer switch. Each reader must see all old parts or all new parts.
- [ ] [G19 · Bound stale access](guarantees-guide.md#g19) — Delay a revocation update. Probe an existing session at the enforcement deadline and verify the fallback.
- [ ] [G20 · Reject stale writers](guarantees-guide.md#g20) — Resume an expired writer, then give a new owner an older source. Reject stale ownership and stale data independently.

## Migrate live

Use when a stored key, schema, writer or interpretation changes. Skip in-memory refactors that leave stored data untouched.

**Trade-off.** Overlapping formats extend rollback options and add reconciliation work.

- [ ] [G21 · Map write authority](guarantees-guide.md#g21) — Map actual write authority per key. Isolate two regions and test which can acknowledge a conflicting request.
- [ ] [G22 · Preserve old invites](guarantees-guide.md#g22) — Open an outstanding link through old and new readers. Preserve the original scope and reject revoked rows.
- [ ] [G23 · Expand the schema](guarantees-guide.md#g23) — Run the new schema with old workers. Check lock waits, cancellation and valid writes still blocked by an old constraint.
- [ ] [G24 · Stress the backfill](guarantees-guide.md#g24) — Pause a backfill, edit a row live, then replay the batch twice. The live value wins and the mismatch count converges.
- [ ] [G25 · Test rollback](guarantees-guide.md#g25) — Write the first incompatible record, fail over and roll back in isolation. Check readers, queues and fallback behavior.
- [ ] [G26 · Retire old constraints](guarantees-guide.md#g26) — Prove replacement guards cover every scope and old readers have drained before dropping a constraint.

## Choose a store

Use when a design introduces or replaces a storage or messaging system. Skip a local refactor with unchanged storage.

**Trade-off.** A new service may simplify one guarantee while adding migration and operational risk.

- [ ] [G27 · Verify capabilities](guarantees-guide.md#g27) — Compare the simplest design and its strongest alternative at equal load. Name the measured cost that reverses the choice.

## Order by key

Use when workers or partitions can reorder conflicting effects. Skip work that cannot conflict or repeat.

**Trade-off.** Serializing a hot key preserves order and can limit throughput.

- [ ] [G28 · Parallelize independent keys](guarantees-guide.md#g28) — Block one key and release unrelated work. Verify independent results complete before that key unblocks.
- [ ] [G29 · Locate conflicts](guarantees-guide.md#g29) — Run A then B and B then A. Compare every visible result. Identify who decides the winner when outcomes differ.
- [ ] [G30 · Define ordering](guarantees-guide.md#g30) — Hold the first handler while the second finishes. Restart. Check committed order and effects per subscriber.
- [ ] [G31 · Stress hot keys](guarantees-guide.md#g31) — Measure the hottest key against one partition’s throughput. Add a worker and verify this key can use it.
- [ ] [G32 · Trace multi-key writes](guarantees-guide.md#g32) — Fail after updating the first of two keys. Verify compensation or reconciliation restores the cross-key invariant.
- [ ] [G33 · Relax ordering](guarantees-guide.md#g33) — Reverse two increments, then repeat one. The reordered sum should match. The replay needs its own duplicate check.

## Follow each handoff

Use when a change saves state, acknowledges work or passes it to another owner. Skip read-only work and local computation.

**Trade-off.** Longer retention and receipts widen the recovery window at a storage cost.

- [ ] [G34 · Trace every handoff](guarantees-guide.md#g34) — Remove the caller at each handoff. Name what survives, who resumes, how long recovery works and what would reveal a missing or repeated effect.
