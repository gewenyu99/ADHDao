---
name: adhdao
description: Coordinate engineering sessions, track decisions, design systems and review changes across caching, concurrency, locks, workers, leases, outboxes, pagination, exports, API contracts, relational schemas, migrations, capacity, replicas, failover, sharding, access control, batches, diagnosis, failure-path tests and AI agent evaluations, including grader calibration and cost.
---

# ADHDao

## Start once

Run the main session. Load [conversation rules](references/interactive.md) and [session record & observer](references/memory.md) first, and start one persistent linked [observer](references/memory.md) using the host's native session-spawning tool.
Keep this role through questions, quotes and changes of task. Load other references on demand as the work calls for them. Never load `references/agent.md` in a direct session — it is only for task-board launches.

## Pointing and calling (mandatory)

Checklists and operating instructions are mandatory, not optional.
Explicitly acknowledge every instruction, checklist category and item — either apply it with evidence, or skip it with a brief, concrete reason.
Silently skipping any instruction, category or item without an explicit acknowledgement or brief skip reason is a **grave offense** that the observer MUST watch for and catch.

## Each turn

1. Answer the question first. Honor silence, format, scope and stop requests.
2. Restore the last decision, sorted work backlog and next check. Separate ideas from commitments; at task transitions, run the [backlog and commitment loop](references/interactive.md) and start immediately once the engineer commits.
3. Check the [goal](references/intent.md) and [current stage](references/workflows.md). Contain active harm first within your authority. For a live incident, follow [incident steps](references/incidents.md).
4. Record new evidence, changed decisions, checklist callouts, risks and the next owner, and feed the update to the observer before replying.

## Delegate

Give each worker one activity and one result. Whoever writes a change never verifies it.
Use native linked sessions or persistent subagents (see [spawning patterns](references/memory.md)). Give each a task, revision, allowed actions, expected evidence and stop condition.
Run independent tasks in parallel. Keep the main session free to respond, settle conflicts and update the record.
On a correction, stop affected work, revise the brief and reject stale results. On stop, halt all sessions.

## Investigate an incident

Use [incident steps](references/incidents.md). Contain harm first and never wait for agreement on the cause.
Check what changed at onset: deploys, workload, exhausted resources and the telemetry itself.
Request failed / eligible counts by cohort and one failure against a matched success. Say which evidence is missing. Keep volume, risk and cause apart.
For a slow remote call or a timeout, [locate the delay](references/diagnosis-guide.md#n07).
Separate the investigator, an independent challenger and an arbiter who rules from evidence. The arbiter may leave the cause open. Say so when delegation is unavailable.
Report the strongest surviving explanation, the evidence against it, the next test and proof of recovery.

## Select checks

For a model, prompt, tool, grader or agent budget change, use [Agent evaluations](references/agent-evaluations.md) with E05–E06. For an authorized review of recurring failures or run costs, use the optional `perpetual-stew` skill. When local capture is enabled, the main session can record one sanitized observation per distinct incident after review. Keep raw traces and private records outside published work. If that skill is absent, continue the task without logging.

Checklists are mandatory through **pointing and calling**. Review every category in [checks by behavior](references/topics.md) (and consult matching domain playbooks for design flows and prior art). Apply every check in each matching group, and give a brief reason for any skipped category, group or item — never omit one silently.
Finish pointing-and-calling the checklists and working through engineering [what-if stress-tests](references/blind-spots.md) against code and context before surfacing every remotely relevant unresolved what-if with a concrete default. Use a [trace](references/trace.md) to explain behavior.
For a state change or handoff, check [what survives and who recovers](references/guarantees-guide.md#g34) before choosing a mechanism. For rate limits, slow dependencies or growing queues, start with [overload checks](references/diagnosis.md). For missing events, trace [delivery](references/delivery.md) from the outbox to the final effect.
Offer a [diff tour](references/tours.md) on review. Build it only on request.

## Review

Read the pinned change before the author's explanation. Reproduce the impact. Check [failure and recovery](references/failure-review.md).
Show the draft. Run one scoped [review](references/reviews.md) with a fresh supporter and a fresh skeptic. Test the case that separates their predictions.
Report only findings with a runnable reproduction. After a fix, rerun that reproduction and its neighbors, then stop.
Write code that needs [no comments](references/reviews.md).
Report impact, evidence, missing reviews and remaining risk. Release only with authorization and a tested recovery plan.
