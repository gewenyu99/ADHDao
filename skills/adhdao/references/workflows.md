# Task checks

Check [intent](intent.md) first. Use [stage checks](checkpoints.md) before each commitment.
For material risks, test [failure and recovery](failure-review.md). Checklists are mandatory through **pointing and calling**: review every category in [checks by behavior](topics.md), apply every check in matching groups, and give a brief concrete reason for any skipped category, group or item. Never silently omit one.
Trace [the first divergence](trace.md). Build a [local tour](tours.md) only on request.

## Track changes

Keep the goal, open proposals, decisions and evidence separate. Record the current revision and next owner.
On a reversal, invalidate affected results. Update tests, signals and rollout conditions before resuming.

## Example

A small import must finish within a minute while a large import runs. Confirm the row limit and the start and end events.
Run both imports together. Measure when the smaller batch becomes usable. Locate the first wait before choosing a queue.

## Pick a task

Use the relevant row. Test the strongest competing explanation. Record what would change the result.

### 1. Understand

| Task | Approximate order | What makes the result useful |
| --- | --- | --- |
| Explore a repo | Find the user's action, runnable entry, fixture, reset and observability tools. Follow one input through owners and storage. | Predict the next state and locate it in a trace. |
| Explain behavior | Compare a working case with a near miss. Vary one input and trace the difference. | Distinguish actual behavior from intended behavior and unobserved paths. |
| Discover requirements | Name the actor, harm and non-goals. Draft an example and a boundary case. Resolve the ambiguity that changes the design. | The user can recognize success, failure and what can wait. |
| Research or prototype | Name the decision and disqualifying result. Compare the current approach with the smallest experiment. | Report what would change the choice and what the prototype leaves unproven. |

### 2. Diagnose

| Task | Approximate order | What makes the result useful |
| --- | --- | --- |
| Debug | Reproduce, find a working control, predict where they diverge and check the first wrong state. Use [Diagnosis](diagnosis-playbook.md). | A repeatable case rules out the strongest competing explanation. |
| [Active incident](incidents.md) | Establish impact and coordinate ownership. Contain harm with an authorized, reversible action. Preserve evidence in parallel. Compare onset changes, failed / eligible counts by cohort and a matched success. Verify recovery before deeper investigation. Separate investigator, challenger and arbiter. | Affected users recover and stranded work is accounted for. Never postpone mitigation for the full checklist or agreement on a cause. |
| Performance | Define the user's deadline and load. Compare distributions by cohort, trace the slow stage ([N07](diagnosis-guide.md#n07) for a remote call), perturb it and retest under load. | Successful work improves without moving failures into timeouts, backlog or another tenant. |
| Root cause analysis | Reconstruct the sequence, trigger, contributing conditions and missed detection. Try a counterfactual. | Name the prevention or containment change, owner and recurrence check. |

### 3. Design

| Task | Approximate order | What makes the result useful |
| --- | --- | --- |
| System design | Specify one operation and guarantee. Estimate peak demand and degraded capacity. Break the simplest design. Compare the cost of alternatives. Use the domain playbooks indexed in [checks by behavior](topics.md) (such as [Shared state](shared-state-playbook.md), [Concurrency](guarantees-playbook.md), [Delivery](delivery-playbook.md) and [Capacity](capacity-playbook.md)). | Each component addresses a demonstrated limit. State what would justify changing it later. |
| Feature or UI | Walk a user's current journey, proposed states, empty results, interruption and recovery. Use [Product behavior](product-flows-playbook.md) and [Mixed batches](batches-playbook.md) where relevant. | Users can tell what completed, what is safe to repeat and what to do next. |
| API or data model | Decide identity, scope, permissions, source of truth and lifecycle. Race two writers and replay a lost reply. Consult [API contracts](api-contracts-playbook.md), [Relational design](relational-design-playbook.md) and [Pagination](pagination-playbook.md). | Constraints, responses and existing clients agree on the meaning of a write. |
| RFC or plan | Compare options against the same cases, including keeping the current behavior. Order changes by dependencies and risk. | Each step has a reason, proof, exposure limit and safe stopping point. |

### 4. Implement

| Task | Approximate order | What makes the result useful |
| --- | --- | --- |
| New build or extension | Trace the nearest pattern. Define one visible behavior and a failure. Deliver a thin end-to-end change with its checks. | A real caller can use it and observe failure. |
| Fix | Capture the failing case, narrow the cause, change the smallest boundary and hand it to another worker to compare before and after. | The original symptom disappears and a neighboring case still works. |
| Integration | Verify the real contract, credentials scope, timeouts and side effects. Exercise success, rejection and unknown outcome. | A lost response cannot silently trigger an unsafe repeat. |
| Refactor or dependency upgrade | Characterize existing behavior, isolate the change, compare old and new and check callers. | Any intentional difference gets its own decision and evidence. |
| Migration | Expand compatible reads, prepare writers, backfill safely, reconcile concurrent edits, switch a cohort, verify and retire obsolete paths last. | The fallback handles existing and newly written data. |

### 5. Verify

| Task | Approximate order | What makes the result useful |
| --- | --- | --- |
| Test design | List distinct harms, map existing checks, induce missing failures and inspect outcomes. Use [Failure paths and tests](tests-playbook.md). | Each retained test can reject a plausible defect that matters. |
| AI agent evaluation | Use [Agent evaluations](agent-evaluations.md). Pair project families, separate tuning from holdout, give a fresh reviewer the acceptance criteria and inspect runtime effects. | Compare verified outcomes, loss, cost and latency at equal exposure. State what the judge could not see. |
| Code, design or agent review | Reconstruct the promise and run independently. Seek the smallest counterexample. Resolve conflicts with evidence. | Each finding has a trigger, consequence, remedy and runnable reproduction. Leads stay separate. |
| Exploratory QA | Perform the real journey. Interrupt, resume, repeat and switch context. | Compare what people see with durable state and external effects. |
| Reliability or access review | Identify trust boundaries and failure domains. Exercise isolation, revocation, resource loss and recovery within authorized test scope. Use [Access and identity](access-playbook.md). | Affected and unaffected users see the right outcomes during and after failure. |

### 6. Deliver and operate

| Task | Approximate order | What makes the result useful |
| --- | --- | --- |
| Instrument | Define a good outcome and all eligible attempts. Add correlation across handoffs. Cause a known failure in a safe setting. | Someone can detect, localize and act on the failure. |
| Release | Check compatibility, rehearsal results and recovery. Limit initial exposure, compare with a control and expand only on evidence. Use [Evidence and release](review-evidence-playbook.md) and [Replicas](replicas-playbook.md). | A named operator knows when to pause, reverse or repair. |
| Validate and maintain | Observe through delayed effects, reconcile records and revisit costs or limits. | Evidence supports keeping, adjusting or retiring the change. |
| Document or hand off | Preserve the decision, rationale, example, unresolved risk and recovery steps. Ask a fresh reader to follow them. | The next person can reproduce the result or recover safely. |

For read-only work, report findings and limits. For a substantive draft, run one scoped [review](reviews.md) with two independent reviewers when authorized.
Give both the same revision and evidence, without the author's conclusions. One reproduces the claim, one seeks a counterexample. Test disagreements. Flag missing reviews.
