# Relational design

Open an ID for the case and verification steps.

## Define identity

Use when a fact, dependency, relationship or key changes. Skip query tuning that preserves row meaning.

**Trade-off.** Splitting tables avoids inconsistent updates but can add joins or make constraints harder to enforce.

- [ ] [D01 · Define one row](relational-design-guide.md#d01) — Write the meaning of one row. Test two organizations, a duplicate membership, removal and a legitimate rejoin.
- [ ] [D02 · Derive candidate keys](relational-design-guide.md#d02) — Derive minimal keys from business rules. Challenge each proposed dependency with two valid rows sharing its determinant.
- [ ] [D03 · Check atomic values](relational-design-guide.md#d03) — Remove or constrain one member independently. If that requires rewriting an opaque group, check the field’s domain.
- [ ] [D04 · Find partial dependencies](relational-design-guide.md#d04) — Hold part of a composite key fixed and change one shared fact. Count rows that must change together.
- [ ] [D05 · Check determinants](relational-design-guide.md#d05) — Try two tenants with different labels for the same role ID. Check candidate keys before decomposing the relation.
- [ ] [D06 · Verify decomposition](relational-design-guide.md#d06) — Rejoin the proposed tables. Check for missing or invented facts and constraints that now require cross-table enforcement.
- [ ] [D07 · Preserve inheritance](relational-design-guide.md#d07) — Set one explicit preference equal to the default. Change the default. Only the inheriting member should change.

## Protect membership

Use when create, revoke or retry can change effective membership. Skip immutable historical reads.

**Trade-off.** A request receipt preserves the original outcome. A business constraint prevents independent duplicate grants.

- [ ] [D08 · Define creation](relational-design-guide.md#d08) — Race two admins granting membership. Retry after a promotion. Preserve the winning actor, role and history.
- [ ] [D09 · Retry after revocation](relational-design-guide.md#d09) — Compare failure before commit with a lost success followed by revocation. The same absent row requires different recovery.
- [ ] [D10 · Separate two identities](relational-design-guide.md#d10) — Send one key twice and two keys for one membership. Verify both request receipts and the single business edge.
- [ ] [D11 · Test both conflicts](relational-design-guide.md#d11) — Exercise request and membership conflicts with both commit and rollback. Verify the waiter sees the correct outcome.
- [ ] [D12 · Record successful no-ops](relational-design-guide.md#d12) — Record a successful no-op on an existing membership. Revoke it and replay both grants. Neither may recreate access.
- [ ] [D13 · Handle missing receipts](relational-design-guide.md#d13) — Remove a receipt after expiry. Distinguish cleanup from rollback before allowing a late client to repeat a grant.
- [ ] [D14 · Fence stale grants](relational-design-guide.md#d14) — Pause a new grant. Advance the revocation epoch while no edge exists. Resume and reject obsolete authority.

## Measure indexes

Use when query direction, filters, projection or row distribution changes. Skip unmeasured speculative indexes.

**Trade-off.** A wide covering index can reduce reads at the cost of page space and write work.

- [ ] [D15 · Check index direction](relational-design-guide.md#d15) — Reverse a composite lookup. Compare leading keys and actual plans for user listings, organization listings and exact pairs.
- [ ] [D16 · Design for the query](relational-design-guide.md#d16) — Map filters, sort, limit and output separately. Compare narrow, composite and covering plans under the same writes.
- [ ] [D17 · Measure heap reads](relational-design-guide.md#d17) — Run with fresh updates. Compare heap fetches, buffers and pages per match before claiming an index-only win.
- [ ] [D18 · Weight by traffic](relational-design-guide.md#d18) — Test rare and common keys on busy and quiet tenants. Weight by requests and compare read latency and write cost.

## Cache permissions

Use when role checks reuse a prior result. Skip fresh reads with no permission cache.

**Trade-off.** A warm cache can save little if the database already holds the index in memory.

- [ ] [D19 · Price role caching](relational-design-guide.md#d19) — Measure repeat lookups within the freshness window. Revoke a role during churn and check both stale access and origin load.

## Price duplication

Use when a derived copy, denormalized field or counter moves work between reads and writes. Skip a single authoritative value.

**Trade-off.** A duplicate saves a join only when no other part of the query still needs it.

- [ ] [D20 · Verify join removal](relational-design-guide.md#d20) — Trace projections, filters, policies and sorting. Remove the candidate join and compare complete endpoint plans.
- [ ] [D21 · Measure stored bytes](relational-design-guide.md#d21) — Weight encoded field sizes by copy count. Measure actual table growth and pages read by unaffected queries.
- [ ] [D22 · Measure rename cost](relational-design-guide.md#d22) — Rename a large tenant under load. Count fan-out writes, retries and latency for unrelated readers.
- [ ] [D23 · Define field freshness](relational-design-guide.md#d23) — Delay a remote update. Check separate freshness and fallback rules for a label and an authorization decision.
- [ ] [D24 · Locate write costs](relational-design-guide.md#d24) — Compare acceptance with visible completion. Include durable staging, background writes and work repeated after restart.

## Repair divergence

Use when a copy can drift silently or a job can miss an update. Skip a single atomic write with no secondary state.

**Trade-off.** Scanning independently finds silent gaps at the cost of reads and repair races.

- [ ] [D25 · Race a rename](relational-design-guide.md#d25) — Pause creation after reading a name. Complete a rename and its fan-out, then resume creation. Compare every copy.
- [ ] [D26 · Audit every shard](relational-design-guide.md#d26) — Drop the change event. Scan the independent source and prove the stale row is discovered without that event.
- [ ] [D27 · Reject stale repairs](relational-design-guide.md#d27) — Change the source after detecting a mismatch. Attempt the stale repair. Verify it cannot overwrite the newer value.
- [ ] [D28 · Restart reconciliation](relational-design-guide.md#d28) — Interrupt a sweep after one shard. Resume and verify coverage, oldest mismatch age and zero changes on the next pass.

## Track role changes

Use when a role changes within a stable relationship. Skip an immutable fact without history requirements.

**Trade-off.** A current row answers who can act now. Historical questions require durable evidence.

- [ ] [D29 · Test uniqueness](relational-design-guide.md#d29) — Hold member and project fixed. Change only the role. Reject a second current row where the pair must be unique.
- [ ] [D30 · Preserve role history](relational-design-guide.md#d30) — Change a role and remove it. Reconstruct actor, scope and prior access at the requested time from retained evidence.
