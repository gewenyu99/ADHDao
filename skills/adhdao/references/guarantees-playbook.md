# Concurrency and guarantees · Playbook

Constructive design flows for invariants, transaction guards, external effects and live migrations backing [Concurrency and guarantees](guarantees.md) and [Concurrency and guarantees cases](guarantees-guide.md).

## Guarantee-first write path

1. **Name the harm, scope and business key first:** Translate the unacceptable outcome into one falsifiable invariant scoped to the smallest tenant/lifecycle business key ([G01](guarantees-guide.md#g01), [G02](guarantees-guide.md#g02)). Enforce cross-table tenant pairing structurally (composite foreign keys) in addition to caller authorization ([G03](guarantees-guide.md#g03)). Whenever a uniqueness scope narrows or widens (e.g. org-wide to per-team), trace every lookup, resend, cache key, delayed job and obsolete constraint together ([G04](guarantees-guide.md#g04)).
2. **Choose the weakest guard that decides the winner across concurrent writers ([G09](guarantees-guide.md#g09)):**

| Guard | Use when | Atomicity boundary & pitfall |
| --- | --- | --- |
| Unique / partial unique / exclusion constraint | Conflict is expressible on persisted columns/ranges ([G10](guarantees-guide.md#g10), [S10](shared-state-guide.md#s10)) | Enforced by the database across all processes, scripts and backfills. Pair unique indexes with targeted `ON CONFLICT` (for exclusion constraints PostgreSQL supports `ON CONFLICT ON CONSTRAINT <name> DO NOTHING`, not `DO UPDATE`); at `READ COMMITTED`, run any follow-up lookup of a skipped insert in a **separate statement**, never a same-statement CTE ([G11](guarantees-guide.md#g11)). |
| Parent-row `SELECT ... FOR UPDATE` or transaction advisory lock | Cross-row count/cap or empty-set check cannot be expressed as a constraint ([G12](guarantees-guide.md#g12)) | Every writer must lock the same existing key on the same connection/transaction before reading ([G13](guarantees-guide.md#g13)); under `REPEATABLE READ` a waiting writer keeps its stale snapshot and can violate the cap. |
| `SERIALIZABLE` isolation | Complex multi-table predicates with low contention | Requires full transaction retry from a fresh read on serialization failure (`40001`), never reusing an earlier read count ([S02](shared-state-guide.md#s02)). |

3. **Separate local commit from remote effects:** Never call an irreversible external provider inside a database transaction ([G15](guarantees-guide.md#g15), [G16](guarantees-guide.md#g16)). Commit the domain row and a durable outbox record together, return the exact achieved milestone (`201`/`202`, not "delivered" — [G05](guarantees-guide.md#g05)), and let an idempotent relay retry with a stable operation key ([G17](guarantees-guide.md#g17), [L04](delivery-guide.md#l04)).
4. **Verify rollback, retries, progress and infrastructure necessity:** Ensure transaction wrappers abort on thrown, caught and returned error values ([G14](guarantees-guide.md#g14)). Make retries preserve newer promotions and audit attribution instead of blindly overwriting on conflict ([G06](guarantees-guide.md#g06)). State explicit liveness/recovery assumptions so locks cannot stall work permanently ([G07](guarantees-guide.md#g07)), justify every added queue or worker against a broken single-store guarantee ([G08](guarantees-guide.md#g08)), and benchmark any proposed new store against the simplest baseline at equal load ([G27](guarantees-guide.md#g27)).
5. **Follow every handoff to the final effect ([G34](guarantees-guide.md#g34)):** Fill one row per handoff before choosing a mechanism. Recheck it when an owner, acknowledgement, retention period or fallback changes.

| Question | Evidence |
| --- | --- |
| What does the acknowledgement prove? | The deployed persistence, replication and failover settings, tested against the failures in scope ([G05](guarantees-guide.md#g05), [S22](shared-state-guide.md#s22)) |
| Which copy is authoritative? | Its version, and how a reader compares against it rather than a lagging copy ([S06](shared-state-guide.md#s06)) |
| Who continues without the caller? | The replacement, its durable input, a stable ID and the last safe checkpoint ([G17](guarantees-guide.md#g17)) |
| How long does recovery work? | Detection, outage and catch-up time against the shortest retention or key expiry ([C38](capacity-guide.md#c38), [L07](delivery-guide.md#l07)) |
| What reveals a missing or repeated effect? | An independent comparison by ID and an alert early enough to act ([L06](delivery-guide.md#l06), [L12](delivery-guide.md#l12), [L13](delivery-guide.md#l13)) |

## Safe publication, live migration and key ordering

- **Versioned publication:** Switch readers via an immutable version pointer so crash on either side shows all-old or all-new state ([G18](guarantees-guide.md#g18)), enforce hard cutoffs on revocation ([G19](guarantees-guide.md#g19)) and reject stale writers/sources independently ([G20](guarantees-guide.md#g20)).
- **Expand-contract live migration:** Map authoritative writers ([G21](guarantees-guide.md#g21), [S31](shared-state-guide.md#s31)), expand schema compatibly while old workers run ([G22](guarantees-guide.md#g22), [G23](guarantees-guide.md#g23)), run idempotent backfills where live edits always win ([G24](guarantees-guide.md#g24)) — verifying target replay exceeds primary inflow before opening logical-replication slots on saturated primaries ([S29](shared-state-guide.md#s29)) — test rollback before cutover ([G25](guarantees-guide.md#g25)), and drop legacy constraints only after old readers drain ([G26](guarantees-guide.md#g26)).
- **Scoped ordering by key:** Partition strictly by conflicting key so one hot or blocked key cannot stall unrelated keys ([G28](guarantees-guide.md#g28)–[G31](guarantees-guide.md#g31)); verify affected rows (`rowCount === 1` / `RETURNING`) on conditional debits ([S01](shared-state-guide.md#s01)), settle cross-shard multi-key transfers with non-blocking pending ledger holds and a single coordinator commit point ([G32](guarantees-guide.md#g32), [S30](shared-state-guide.md#s30)), and relax ordering only for genuinely commutative operations paired with duplicate detection ([G33](guarantees-guide.md#g33)).

## Prior art

- **Berenson et al. (SIGMOD 1995):** *"A Critique of ANSI SQL Isolation Levels"* — defines write skew, lost updates and why snapshot/`REPEATABLE READ` isolation still permits cross-row invariant violations without explicit locking or `SERIALIZABLE`.
- **Danilo Sato (2014, Martin Fowler):** *"Parallel Change"* (Expand-Migrate-Contract) — canonical three-phase workflow for backwards-compatible schema, writer and constraint transitions without downtime; paired in practice with PostgreSQL `CREATE INDEX CONCURRENTLY`, PostgreSQL `pgroll` (dual-view expand-contract migrations) or GitHub `gh-ost` (MySQL triggerless binlog-backed online DDL).
- **PostgreSQL `INSERT ... ON CONFLICT` & Exclusion Constraints:** Atomic database-level conflict resolution and GiST range exclusion constraints enforcing uniqueness and non-overlapping intervals across every client.
- **Martin Kleppmann (2017):** *Designing Data-Intensive Applications* (Chapters 7, 9 and 11) — weak isolation anomalies, linearizability, total order broadcast, consensus trade-offs and avoiding dual-write drift via log-based change streams.
