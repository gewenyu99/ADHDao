# Delivery and recovery

Open an ID for the case and verification steps.

## Leases and redelivery

Use when workers claim, extend, acknowledge or retry leased work. Skip pure reads without a lease.

**Trade-off.** Long leases slow recovery. Short leases can leave two owners running at once.

- [ ] [L01 · Resume an expired owner](delivery-guide.md#l01) — Pause A past lease expiry. Let B finish, then resume A. B’s result survives.
- [ ] [L02 · Crash around acknowledgement](delivery-guide.md#l02) — Stop before commit, after commit and after acknowledgement. Every accepted job reaches a known outcome.
- [ ] [L03 · Quarantine a poison job](delivery-guide.md#l03) — Force permanent failure. Bound attempts, let the next job run and replay the original ID after repair.

## Outbox and reconciliation

Use when a committed change owes another system work. Skip signals explicitly allowed to disappear.

**Trade-off.** An outbox closes the local commit gap. Publication and application can still fail independently.

- [ ] [L04 · Stop the relay](delivery-guide.md#l04) — Abort one write. Commit another while the broker is down. Only the committed event may escape.
- [ ] [L05 · Reorder deltas](delivery-guide.md#l05) — Deliver sequence 3 before 2. Preserve both increments and ignore a repeat of 3.
- [ ] [L06 · Reconcile effect IDs](delivery-guide.md#l06) — Compare committed, published and applied IDs. Equal totals can hide one missing and one repeated effect.
- [ ] [L07 · Outlive provider deduplication](delivery-guide.md#l07) — Lose a successful reply and retry after the provider’s key expires. Reconcile before resending.

## Stream recovery

Use when consumers checkpoint, replay history or rebuild projections. Skip isolated job retries without ordered history.

**Trade-off.** Frequent commits reduce replay. Committing beyond unfinished work silently drops it.

- [ ] [L08 · Reassign a partial batch](delivery-guide.md#l08) — Finish 43 before 42, then reassign the partition. The replacement must still process 42.
- [ ] [L09 · Rebuild one subscriber](delivery-guide.md#l09) — Replay a projection from history. Its sibling subscriber must send no second email.

## Attempt identity

Use when a worker can claim the same job again or writes output outside the lease’s store. Skip work that never expires or changes owner.

**Trade-off.** Separate output per attempt prevents overwrites and leaves abandoned files to clean up.

- [ ] [L10 · Reclaim the same job](delivery-guide.md#l10) — Let A claim, expire, lose the job to B and claim it again. A’s first attempt must fail to renew or complete.
- [ ] [L11 · Overwrite the output](delivery-guide.md#l11) — Let a stale attempt upload after the winner publishes. The published file’s bytes must not change.

## Watch the outbox

Use when a relay publishes saved events or separate consumers each owe an effect. Skip a direct call whose result the caller sees.

**Trade-off.** An alert per consumer finds partial failures and adds thresholds to maintain.

- [ ] [L12 · Find one stuck event](delivery-guide.md#l12) — Strand one event while thousands publish. Alert on the age of the oldest unconfirmed event, including claimed ones.
- [ ] [L13 · Stop one consumer](delivery-guide.md#l13) — Stop the email consumer and keep analytics running. Publication stays healthy. The email alert must still fire.
- [ ] [L14 · Fill the outbox](delivery-guide.md#l14) — Block the broker under normal writes. The alert and the intake limit must act before the database fills.

## Renew a lease

Use when a worker extends a lease or visibility timeout during long work. Skip jobs that always finish within one fixed lease.

**Trade-off.** A cap on total hold time frees hung jobs and can interrupt slow healthy ones.

- [ ] [L15 · Bound the heartbeat](delivery-guide.md#l15) — Hang a handler while its heartbeat keeps running. Release the job at a fixed limit.

## Return failed work

Use when dead letters or a stored backlog go back into service. Skip a first delivery that never failed or waited.

**Trade-off.** A slow redrive protects new work and delays the oldest effects.

- [ ] [L16 · Redrive in steps](delivery-guide.md#l16) — Return a small sample under a rate cap. Crash the redrive after its first effect. Resume without a loss or repeat.
