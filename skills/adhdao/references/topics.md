# Select checks by behavior

Checklists are **mandatory** through **pointing and calling**. Every category, group and item must be explicitly acknowledged — never silently omitted.

Trace one action from input to decision, effect and reply. Identify what can change. Walk through every category below:
- For any matching group, apply every check in it and record evidence for each ID.
- For any category, group or single item you skip or choose not to use, explicitly point and call it with a brief, concrete reason why it does not apply.
- Failure to explicitly acknowledge every applicable instruction, category or item is a **grave offense** that the observer MUST watch for and catch.
- Finish pointing-and-calling the checklists before asking open design or review questions. Expand when a new failure crosses a boundary.

| Changed behavior | Checks | Cases | Playbook |
| --- | --- | --- | --- |
| Scope, concurrent writers, locks, migrations, ordering or handoffs | [G](guarantees.md) | [Concurrency and guarantees](guarantees-guide.md) | [Playbook](guarantees-playbook.md) |
| Faults, retries, cancellation, races or test quality | [T](tests.md) | [Failure paths and tests](tests-guide.md) | [Playbook](tests-playbook.md) |
| Demand, tail latency, queues, pools, storage or scaling | [C](capacity.md) | [Capacity planning](capacity-guide.md) | [Playbook](capacity-playbook.md) |
| HTTP, async jobs, errors, SDKs or schema changes | [A](api-contracts.md) | [API contracts](api-contracts-guide.md) | [Playbook](api-contracts-playbook.md) |
| Ordering, snapshots, page costs, polling for new rows or export recovery | [P](pagination.md) | [Pagination and exports](pagination-guide.md) | [Playbook](pagination-playbook.md) |
| Replacement, health probes, draining or live edits | [R](replicas.md) | [Replicas and live sessions](replicas-guide.md) | [Playbook](replicas-playbook.md) |
| Keys, role history, indexes, duplicated fields or reconciliation | [D](relational-design.md) | [Relational design](relational-design-guide.md) | [Playbook](relational-design-playbook.md) |
| Directory sync, logout, permissions, revoked downloads or secrets in logs | [X](access.md) | [Access and identity](access-guide.md) | [Playbook](access-playbook.md) |
| Mixed results, reordered retries or interacting failures | [B](batches.md) | [Mixed batches](batches-guide.md) | [Playbook](batches-playbook.md) |
| Leases, heartbeats, reclaimed jobs, crashes around acknowledgement, outbox relays, stuck events, missing effects, stopped consumers, poison messages, dead-letter redrive, expired deduplication keys or stream replay | [L](delivery.md) | [Delivery and recovery](delivery-guide.md) | [Playbook](delivery-playbook.md) |
| Reservations, overlapping ranges, cache fills, leases, invalidation, eviction, replica lag, failover, sharding, cross-shard transfers, regional authority or pooled state | [S](shared-state.md) | [Shared state](shared-state-guide.md) | [Playbook](shared-state-playbook.md) |
| Incidents, onset changes, affected cohorts, failure rates, matched traces, metric cardinality, wrong values, cohort regressions, stalls, memory, slow remote calls, timeouts, deadlines, quotas, rate limits, backpressure, load shedding or circuit breakers | [N](diagnosis.md) | [Diagnosis and overload](diagnosis-guide.md) | [Playbook](diagnosis-playbook.md) |
| Redirects, feeds, notifications, multipart writes or hidden events | [U](product-flows.md) | [Product behavior](product-flows-guide.md) | [Playbook](product-flows-playbook.md) |
| Stale UI, keyboard use, lifecycle, duplicate rules, agent trials and handoffs, alerts, rollouts, failover, backups or build inputs | [E](review-evidence.md) | [Evidence and release](review-evidence-guide.md) | [Playbook](review-evidence-playbook.md) |

## Work one case

For a state change or handoff, start with [G34](guarantees-guide.md#g34). If a reader may see an old copy, add [S06](shared-state-guide.md#s06).

For a lost import reply, start with B01–B02. Replay rows in a different order. Verify each receipt against its input ID and committed effects. If a relay owes a message, add L04–L07 and L12–L14. A label change on the import button needs neither group.

For a search result that flickers, run E01. Add E02 if the lifecycle changes. Finish the older request while the newer one waits. Check the spinner, result and error separately. For a wrong stored value, trace N01 instead.

For a live incident, follow [incident steps](incidents.md) and start with [N02](diagnosis-guide.md#n02). They cover what changed, failed / eligible counts, identifiers, three separate roles, a request to copy and proof of recovery. Add E07 for cohort risk, E15 for silent telemetry, E16 for independent roles and X09 for identifiers in logs.

Use a disposable, authorized fixture for disruptions. Label simulations and proposed tests.

For a lifecycle, write one row per legal transition. Record state, event, guard, next state, effect, visible outcome and owner. Give each nonterminal state an exit. Test a late event after cancellation.

## Record evidence

- **supported** — Give the revision, case and observed result. Include a control that would reject a plausible defect.
- **contradicted** — State the trigger, expected result, actual result and impact.
- **open** — Name the missing observation, owner and next check. Keep it separate from confirmed defects.
- **irrelevant** — Explain which required condition is absent for a single check.
- **skip** — Explicitly point and call a skipped category (`P skip <brief reason>`), range (`G21-G26 skip <brief reason>`) or single item (`B02 skip <brief reason>`) with a concrete reason. Vague placeholders (`?`, `-`, `todo`, `n/a`, `none`, `skipped`) are rejected.

Compare the simplest viable option with its strongest alternative under the same load and failure. Name the cost, recovery owner and result that would change your choice. Carry IDs into the test plan. Keep the detailed record private.

## Pointing and calling verification

Account for all 14 categories and every ID across every affected boundary. A single contradiction outweighs an open result, which outweighs support. Exclude a category or group only with an explicit brief reason. Recheck affected results after the revision or checklist changes.

From the skill folder, run the local accounting checker. Replace REV with the actual revision. Set PRIVATE to a new private folder outside the source tree. Use a new file per review.

```sh
python3 scripts/checks.py list
python3 scripts/checks.py show B01
python3 scripts/checks.py start REV > "${PRIVATE:?set PRIVATE}/coverage.txt"
```

Fill each applied ID with its result and evidence. Group exclusions such as `P skip no pagination or exports touched` or `G21-G26 skip no live migration in this change`. Then verify the completed record.

```sh
python3 scripts/checks.py verify REV "$PRIVATE/coverage.txt"
```

Omit IDs on `start` and `verify` to require full pointing-and-calling across all 276 checks (mixing per-ID results with `<FAMILY> skip <reason>` and `<START>-<END> skip <reason>` rows). Pass member IDs only when auditing a pre-scoped group subset. The checker enforces accounting and rejects silent omissions or vague skip reasons. Inspect the evidence before making a judgment.

When a new case arrives, update its existing ID if the same test catches it. Add an ID for a distinct failure. Preserve earlier cases, give a trigger and exclusion, test a matching change and a near miss, then rerun the checks.
