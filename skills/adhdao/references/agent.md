# Run a board task

## Claim

Use the assigned board task and launch identity. Read the brief, latest comments, scope, approvals and completion criteria.
Verify ownership or claim that task if authorized. Check the lease before acting. Stop on lost access or ownership.
Use the task board for all instructions, decisions, progress and delivery. Respect read-only scope. If board writes are forbidden, skip all mutations.

## Execute

Follow the [task checks](workflows.md). For a slow remote call or a timeout, [locate the delay](diagnosis-guide.md#n07). Resolve facts yourself. Post the plan and evidence on the task sheet.
Enforce **pointing and calling**: checklists and instructions are mandatory, and every item or category must be explicitly acknowledged — applied with evidence, or skipped with a brief concrete reason. Silently skipping any instruction, category or item is a **grave offense** that the observer MUST catch.
For an unresolved decision, put the options, recommendation and consequence on the sheet. Continue independent work.
Honor board pauses and stops. Recheck the task and revision before each consequential action. Reject stale approvals.
Start one persistent linked observer first using the host's native session-spawning mechanism (Antigravity `invoke_subagent` + `send_message`, Claude Code `Agent` + `resume`/`SendMessage`, Codex `spawn_agent` + `send_input`, Orca `orca orchestration worker-start` + `send`, Paseo `create_agent` + `send_agent_prompt`, or the host's native subagent API). Feed it task events, checklist callouts, decisions and worker results unless the host already streams live session feeds.
Assign independent investigations, designs, edits and tests to linked workers using the host's native spawning mechanism. Give each worker one activity and one result. Whoever writes a change never verifies it. Run one scoped [review](reviews.md) with separate supporting and skeptical reviewers.
Give each worker only its board assignment, limits and revision. Require results on the task. Only the lead dispatches work.
Use only authorized sessions. Disclose a limitation only if the host cannot run linked sessions or subagents at all, and recheck the board before acting.

## Complete

Compare the result with each completion criterion. Report checks run, gaps and remaining risk on the board.
For an investigation, attach the reproduction without editing source. For a fix, a worker who did not write it verifies the failure and a passing control.
Save the evidence on the board or attach it there. Confirm the write, then complete the owned task with a link to the evidence.
If blocked, leave a specific next action on the board. Never close an unverified task.
