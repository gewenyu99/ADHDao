# Relational design · Cases

[Short checks](relational-design.md) · [Playbook](relational-design-playbook.md)

- [D01–D07 · Define identity](#d01)
- [D08–D14 · Protect membership](#d08)
- [D15–D18 · Measure indexes](#d15)
- [D19 · Cache permissions](#d19)
- [D20–D24 · Price duplication](#d20)
- [D25–D28 · Repair divergence](#d25)
- [D29–D30 · Track role changes](#d29)

## D01

**Define one row.** A user with exactly one current organization may carry a foreign key to it. Many-to-many membership needs a relation of its own. A generated membership ID can be useful for references, yet two distinct generated IDs can describe the same edge. Repeated periods of membership change the identity again.

**Verification.** Write one sentence defining the row and distinguish current state from membership history. Try the same user in two organizations, a second grant in one, and rejoining after removal. Give each legitimate case an identity and enforce the current edge's uniqueness where required.

Try a second role on the same edge, then delete its parent. Verify retained history and remaining relationships follow the declared cardinality and ownership.

## D02

**Derive candidate keys.** A dependency X → Y means equal X implies equal Y in every legal instance. A superkey determines all attributes. A candidate key is a minimal superkey. Prime attributes belong to at least one candidate key. Sample rows can disprove a proposed dependency, but seeing one organization per user today cannot establish that rule forever.

**Verification.** Enumerate all candidate keys, including any alternate business keys, and challenge each dependency with two valid rows or a later product state. Verify that adding a surrogate primary key leaves the natural invariants enforced. Prefer stable identifiers to mutable names or localized display labels.

## D03

**Check atomic values.** Under the conventional flat relational model, each attribute holds a single value from its domain. A membership list packed into a text column hides facts that need independent validation. Several distinct numeric attributes are fine. A timestamp can be atomic for this purpose despite its components. Even a row with a unique primary key can contain a repeating group.

**Verification.** Identify the smallest facts requiring independent queries, foreign keys, uniqueness or updates. Try to remove one member and validate each member ID. Use a separate relation for independent facts. Document why a structured value treated as a single domain object can remain together.

## D04

**Find partial dependencies.** A relation in 1NF satisfies 2NF if every non-prime attribute depends fully on every candidate key. For the key (organization, user), organization_name depends on organization alone and user_name on user alone. Renaming one organization now requires coordinating many copies. A role selected per membership can depend on the full pair.

**Verification.** For each candidate key, ask whether a proper subset determines any non-prime attribute. Show a concrete edit that would update multiple copies of one fact. Move that fact to its determinant and test an organization with no memberships.

## D05

**Check determinants.** For each nontrivial implied dependency X → A with a single attribute A outside X, 3NF requires X to be a superkey or A to be prime. BCNF requires X to be a superkey. If global role_id determines role_name, the role ID generally cannot identify a membership and role_name is non-prime. This can pass 2NF and fail 3NF.

**Verification.** Verify the actual scope of the role dictionary. A tenant-specific label may depend on (org_id, role_id). A repeated literal role with no separate role metadata does not by itself imply a 3NF violation. Review dependencies before adding a lookup table.

## D06

**Verify decomposition.** Decomposing a record along an unsupported dependency can create spurious combinations when joined back. A lossless decomposition reconstructs exactly the original relation. Dependency preservation allows the original rules to be enforced using constraints local to the components. A historical name at signing and today's name can be genuinely different facts.

**Verification.** Check whether the shared attributes determine one side of each binary split under the dependencies. Trace how each constraint is enforced after the split. Test a rename, insertion without children, deletion of the last child and reconstruction with two similar entities. Use examples as checks alongside the dependency argument.

## D07

**Preserve inheritance.** A user can inherit English in one organization and deliberately choose English in another. Persisting the effective value everywhere freezes inheritance. Replacing every explicit value that happens to equal today's default with NULL destroys the user's choice. A later change exposes both bugs.

**Verification.** Store the default on the organization and a nullable override on the edge. Resolve at read time. Change a shared default while testing an explicit equal value, an inherited value, a cleared override, an invalid locale and a user with no membership. Distinguish zero result rows from a null override.

For a current membership, keep the explicit preference on the relationship.

```sql
SELECT COALESCE(m.language_override, o.default_language) AS effective_language
FROM memberships AS m
JOIN organizations AS o ON o.id = m.org_id
WHERE m.org_id = $1 AND m.user_id = $2;
```

A user row need only participate if its fields or policies are required. For a valid membership both NULL and explicit English may display English today. Change the default to French. Only the inherited value should change.

## D08

**Define creation.** Two authorized administrators can intend the same membership. If the second request updates created_by or role_id, a late retry can erase attribution or undo a later promotion. Creating an existing user's membership has a different transaction boundary from provisioning a new account or sending an invitation.

**Verification.** Derive actor identity from authorization. For create-if-absent, target the membership key and leave the existing edge untouched. Define the response for identical and incompatible roles separately. Test the winning actor and the number of rows and external effects. Keep historical audit records independently if attribution must outlive deletion.

For an existing user, one role per membership and a contract that preserves the first creator, use the narrower conflict target.

```sql
INSERT INTO memberships (org_id, user_id, role_id, created_by)
VALUES ($1, $2, $3, $4)
ON CONFLICT (org_id, user_id) DO NOTHING
RETURNING org_id, user_id, created_by;
```

A returned row indicates creation. An empty result indicates a skipped insert in this example. To promise that a particular role was granted, check the existing role on the conflict path. Do not treat all errors as duplicates.

## D09

**Retry after revocation.** In history A the grant fails before commit. In B it commits, loses its HTTP response and is revoked. Both show an absent member when the retry arrives. A new insert is appropriate only in A. The membership key protects the present. A durable record of the earlier operation distinguishes these histories.

**Verification.** Draw both timelines. Keep the outcome independently of membership deletion. Authenticate and authorize any replay. Return the agreed historical outcome without re-executing the grant, and use a current-state read to answer whether access exists now. Assert that replay after revocation leaves access absent.

## D10

**Separate two identities.** A single request can be delivered twice. Separately, two admins with different request keys can race for the same edge. Scope the first key to tenant, authenticated actor and operation, bind it to normalized inputs, and keep the independent resource key. A new client key must never bypass authorization or the business invariant.

**Verification.** In one database transaction claim the scoped request, apply the change only if claimed, and persist the outcome. For a repeat compare the request parameters before returning stored data. Reject divergent reuse. Crash before the commit and lose the reply after commit. Check both tables from another transaction.

For a membership-only endpoint, use a request table keyed by (org_id, actor_id, request_key). Keep target user, role, status and any response fields required by the replay contract. Do not cascade-delete this history with the membership.

1. Authorize the actor and start the transaction. Insert the request record with a scoped conflict target, DO NOTHING and RETURNING.
2. On conflict, read the saved record in a fresh statement. Reject a different target or role. Replay a matching complete result without writing the membership.
3. On a new claim, attempt the membership insert. Resolve the outcome, including an allowed no-op. Store it on that exact request record and check one row changed.
4. Commit before replying. Treat a lost commit acknowledgement as ambiguous. Retry under the same key. Make separately delivered notifications recoverable via a durable intent tied to actual creation.

## D11

**Test both conflicts.** In PostgreSQL a simultaneous retry can wait at the request key. Independent actions can pass that step and wait at the membership key. If the writer aborts, the waiting insert may proceed. If it commits, DO NOTHING returns no inserted row. An initial snapshot can miss the conflicting row even though the unique index saw it.

**Verification.** Use a separate SELECT statement at READ COMMITTED to retrieve the committed winner after a conflict. Verify handling at other isolation levels separately. In a two-connection test hold A open, observe where B waits and force both commit and rollback. A successful transaction can still overlap other operations.

## D12

**Record successful no-ops.** Alice creates the member. Bob independently asks to add the same person, receives a no-op and loses the reply. Someone revokes access. If only effective inserts are remembered, Bob's retry now becomes a grant. This failure survives tests replaying Alice alone.

**Verification.** Record the agreed outcome for both actions, including a no-op. Delete the membership, replay each key separately, and assert that neither restores access. Send a fresh authorized grant as a control. Verify response bodies follow the chosen contract, including empty responses.

## D13

**Handle missing receipts.** With a single atomic writer, another transaction normally cannot see its uncommitted placeholder. After a conflict a missing or incomplete result can indicate a broken writer or cleanup between statements. Deleting a receipt before a retry arrives can make an old operation appear new. An exception after losing the commit reply cannot prove rollback.

**Verification.** Compare the retention horizon with retries, offline clients and delayed queues. Define how to reject or reconcile expired or ambiguous actions. If the record cannot be trusted, stop the mutation and surface an actionable error. Test cleanup racing with replay. Verify wrapper rollback behavior and log diagnostic identifiers without sensitive payloads.

## D14

**Fence stale grants.** A request can claim a fresh operation key and pause before inserting. A different actor adds and then removes the member. The paused insert can now succeed for the first time. Deduplicating prior executions does not decide which overlapping action should win.

**Verification.** Ask whether the revocation must supersede already initiated grants. If so, retain a per-edge epoch even while the membership is absent. Establish the expected epoch at the defined decision point. Coordinate validation and effect with revocation on the same durable guard. Pause the grant, commit removal and resume it. Check that only a genuinely new authorized decision can restore access.

## D15

**Check index direction.** Reversing (org_id, user_id) preserves pair uniqueness. In PostgreSQL the primary key creates an ordered B-tree with the leftmost column grouping the entries. A user's memberships can be scattered among many organizations. A reverse scan traverses that same ordering backward. A planner might choose skip scans for a later attribute when the leading column has few values.

**Verification.** Compare exact pair lookup, listing an organization and listing a user. For a user lookup consider just (user_id) first. A second uniqueness rule on the reversed pair is usually redundant. Inspect the plan on the deployed version and data distribution.

## D16

**Design for the query.** For SELECT org_id, role_id WHERE user_id = …, an index on user_id locates the matches. Adding org_id as a key supports ordering or seeking by organization within a user. It still lacks role_id. INCLUDE can carry return values without defining their sort order.

**Verification.** Map WHERE, ORDER BY, LIMIT and projected columns separately. Compare the narrow index, (user_id, org_id) and (user_id) INCLUDE (org_id, role_id). Retain both ordering and coverage only if justified. Include updates of the payload columns in the write benchmark.

Compare these alternatives individually for the measured workload.

```sql
CREATE INDEX by_user ON memberships (user_id);
CREATE INDEX by_user_org ON memberships (user_id, org_id);
CREATE INDEX by_user_cover ON memberships (user_id) INCLUDE (org_id, role_id);
```

Each starts with user_id. Only the second directly orders matches by org_id. Only the third contains both output fields for this example. A wider index adds write work and can restrict optimizations when included fields change.

Read a nonexecuting plan first. Measure only against disposable representative data. Compare estimated and actual row counts, loops, rows removed, sort and I/O. Check the leading columns separately for tenant-scoped and cross-tenant queries.

## D17

**Measure heap reads.** A PostgreSQL B-tree leaf points to a heap row version by block number and item slot. Nearby entries can point to distant pages. A covering index can avoid heap access only when the index holds the required data and visibility can be established without consulting that heap page. Recent updates can change the benefit.

**Verification.** Compare matching rows, buffers and Heap Fetches for index-only plans under representative write churn. Account for shared and OS caches before inferring physical reads. Large scans may favor sequential access. In-memory access still has locality and CPU costs.

## D18

**Weight by traffic.** If 99% of users have at most four memberships, the remaining 1% could still generate 80% of requests. At 5,000 calls/s that would be 4,000 calls/s for the large group. The distribution of visitors differs from the distribution of traffic.

**Verification.** Sample request-weighted membership counts, including busy and quiet tenants. Compare latency percentiles, database CPU, pages, index size, maintenance cost and write tails using representative queries and concurrency. Capture baseline plans before changing indexes. EXPLAIN ANALYZE executes the query. Use an appropriate test environment when authorized.

## D19

**Price role caching.** Five thousand lookups/s could be five thousand unrelated users or a small hot set. Reusing data pages inside the database can already avoid repeated disk work. A new application cache adds another path through which a removed user might retain access.

**Verification.** Measure repeated lookups within the allowed freshness window, cache hit rate, misses during churn and origin capacity after cache loss. Determine whether the field is merely displayed or used to authorize an action. Revoke an active user's access and test enforcement through every reader.

## D20

**Verify join removal.** Ask for the trace that motivated the proposal. A join to a small, indexed, warm table might be cheap while a large join can dominate execution. Copying organization_name still leaves a join when the endpoint reads the organization's default language for an inherited preference.

**Verification.** Trace every projected column, filter, policy, sort and fallback. Compare execution plans for the whole endpoint on the same workload, including any remaining join. Estimate the maximum gain from eliminating its measured cost before paying ongoing maintenance.

## D21

**Measure stored bytes.** PostgreSQL BIGINT costs eight bytes. VARCHAR(500) and VARCHAR(50) store the same short name at the same width. The limit is in characters. Actual encoded bytes, headers, alignment, padding of fixed CHAR, compression and out-of-line storage affect the result. A large tenant's name is copied far more often than a small one's.

**Verification.** Sample octet_length of the source value weighted by membership counts. Compare actual row and relation sizes, pages read and cache behavior on both layouts. An extra 40 bytes over 100 million rows is 4 GB of raw payload before overhead and replicas. Include indexes only when their contents or structure change. Measure extra write work on indexes separately during a mass update.

## D22

**Measure rename cost.** Wider rows can fit fewer per heap page, so reading thousands of memberships may touch more pages even for a query that never displays the name. A rename that happens once a year can still rewrite millions of rows at once, generating log traffic, lock contention and replication lag.

**Verification.** Measure an unaffected listing, an index-only path and a large tenant's rename. Bound the worst burst, including retries, background cleanup and replica catch-up. Compare a join, a smaller read model and a separately refreshed projection. Keep the simplest path that meets the target.

## D23

**Define field freshness.** A display label may be allowed to lag while a role used for authorization has a much tighter deadline. Organization-based partitioning can colocate fan-out in one database. User-based partitioning can turn the same rename into a multi-shard change. Replication and sharding impose different costs.

**Verification.** Map the authoritative copy, allowed age, failure fallback and reader locations for each field. Trace a read during propagation. For strict consistency prefer an authoritative read or a verified atomic publication path. If stale display is allowed, establish a measurable convergence deadline.

## D24

**Locate write costs.** Appending a self-contained event can shorten acknowledgement latency and permit batched application to relational tables. It also creates unfinished work. Maintaining a cached member count makes reads cheaper but every add or removal may contend on one organization's counter.

**Verification.** Compare acceptance, visible completion, throughput and total work separately. Include durable input retention, worker restart and what happens when application falls behind. Verify a derived counter changes only on real membership transitions and can be reconstructed from the authoritative set. If one counter is hot, try split counters and check that their sum matches the source.

## D25

**Race a rename.** Creation reads Cedar. The organization becomes Maple and the rename worker updates every existing membership. Only then does creation insert the saved Cedar value. All operations can succeed, the queue can be empty and the copy can be wrong indefinitely. Replaying failed jobs cannot find this case.

**Verification.** Pause creation after its read. Commit the rename, finish its propagation and resume creation. Check the authoritative name against the copy through a fresh connection. Require prevention or repair within the agreed deadline. Repeat with a new insertion behind a running scan's cursor.

For a local write path, read the name from the authoritative parent with FOR SHARE inside the same short transaction as the membership insert. If a rename updates that same row, it must wait for the insert, or creation must read the already committed new name. Publish rename work only after commit, for example from a transactional outbox. This narrows one race. The independent scan still protects against older writers and lost notifications. If the stored names agree but the screen is stale, check the serving replica and cache before rewriting correct data.

## D26

**Audit every shard.** A repair trigger derived solely from the rename queue shares that queue's blind spots. Even a high-water mark on changes misses an older key inserted late. An independent scan over stable membership keys eventually revisits that key while the data is stable.

**Verification.** Define the source of truth. Visit bounded pages of existing keys including correct rows. Compare each page to the source with null-safe equality. Checkpoint the last examined key only after repair or durable handoff. Cycle back to the start. Budget each shard's coverage interval, retries and repair time against the staleness limit. Detect missing parents separately.

For a local PostgreSQL database, this example inspects one organization per batch. Use a separate first-page query without the lower bound, then bind the last examined user ID. Visit all organizations before declaring a sweep complete.

```sql
WITH batch AS (
  SELECT org_id, user_id, organization_name
  FROM memberships
  WHERE org_id = $1 AND user_id > $2
  ORDER BY user_id
  LIMIT $3
)
SELECT b.user_id, b.organization_name, o.name,
       o.id IS NULL AS missing_parent,
       b.organization_name IS DISTINCT FROM o.name AS drift
FROM batch AS b
LEFT JOIN organizations AS o ON o.id = b.org_id
ORDER BY b.user_id;
```

The client advances on the last examined user even if the entire page is clean. Use the parent key and the affected user IDs for repairs. A missing parent requires investigation and a separate policy. For separate shards, compare bounded batches with an authoritative versioned source through the owning service.

Check the economics before committing to this design. A full sweep of 100 million rows in ten minutes requires inspecting about 167,000 rows per second, before repairs and retries. Compare this background load with the cost saved on the actual read path. Prefer narrower incremental checks where helpful, while retaining a way to find omissions outside the changed set.

## D27

**Reject stale repairs.** A worker detects Cedar versus Maple. Before repair, a new rename publishes Birch. Blindly writing the queued Maple payload resurrects stale data. A monotonic source revision lets writers reject regressions, but a copied revision alone cannot prove that the value is correct.

**Verification.** Re-read the authoritative row at repair time. In a local transaction lock the source against concurrent renames before updating the affected current copies, or use an equivalent atomic version check at the destination. Check the key still matches and repair only the intended field. Race repair with a second rename and membership deletion. Never recreate a deleted membership to fix its label.

For a single organization in the same PostgreSQL database, assume renames update the parent row and repairs use READ COMMITTED. Use one connection and a short transaction, handling rollback at the transaction boundary.

```sql
BEGIN;
SELECT id FROM organizations WHERE id = $1 FOR SHARE;
-- If absent, abort the repair and investigate.
UPDATE memberships AS m
SET organization_name = o.name
FROM organizations AS o
WHERE o.id = $1 AND m.org_id = o.id
  AND m.user_id = ANY($2::bigint[])
  AND m.organization_name IS DISTINCT FROM o.name;
COMMIT;
```

Bind the organization and a bounded list of candidate IDs. Locking the source while reading its current value and updating the page prevents a rename interleaving with this repair. A rename can still happen after commit. Use the same safeguards on ordinary propagation and repeat independent sweeps. Budget for lock waits, use a consistent lock order and retry safely. This example repairs a current label only. Never apply it to a historical value or a permission decision.

## D28

**Restart reconciliation.** A worker's successful exit says nothing about rows it never examined. A scan stopped at the same bad tenant can leave other tenants stale while aggregate mismatch counts fall. A second complete pass with no changes provides useful evidence after writes settle.

**Verification.** Track last full sweep per shard, mismatch count and age, repair successes, unresolved exceptions and remaining deadline. Re-run a committed batch after losing its checkpoint. Verify no duplicate effects, no unrelated writes and no lost newer values. Bound repair traffic and alert on stale coverage even when the mismatch count is zero.

For a ten-minute freshness budget, a six-minute worst-case gap between visits, two minutes of repair queue delay and one minute of execution leave one minute for retries. Measure the maximum per shard, including recovery from missed runs. If there is no feasible bound, change the read strategy or the propagation guarantee.

## D29

**Test uniqueness.** At most one active role per member and project means the pair determines the current role. Adding a column to a unique key gives rows another way to differ. A unique triple accepts both (123, 456, viewer) and (123, 456, editor). Two separate role tables can also accept one each. Neither design enforces mutual exclusion by itself.

**Verification.** Hold the identity fixed and vary one mutable field. Confirm the forbidden pair cannot coexist, including under competing writes. As controls, allow another member in the same project, the same member in another project, and a role change on the original assignment. For a current-only relation use non-null foreign keys, uniqueness on (project_id, member_id) and a non-null role constrained to the permitted values. A generated assignment ID can coexist with this rule. If the same project ID spans multiple workspaces, identify the workspace that actually scopes the rule.

## D30

**Preserve role history.** A current role answers who can edit now. After an editor becomes a viewer, the new value alone cannot establish what role they held when they made a change yesterday. Ask whether anyone needs the change history, the effective role at a past instant or the authorization decision for a particular action. Each requires different evidence. If only current state matters, an update may suffice.

**Verification.** Where history matters, record the initial assignment, subsequent changes and removal with a stable subject, scope, actor, old and new values and an unambiguous order. Distinguish effective time from recording time if changes can be backdated. Commit the update and required history together, or derive state from a durable history. For proof of a past authorization, preserve the policy and facts used for that decision. Reconstruct the state immediately before and after a change. Abort between writes, retry after losing the reply, and verify there is exactly one record per committed transition and none for an aborted change.
