# Session record

Keep a private record per task outside published source. Exclude secrets, transcripts and private reasoning.
The main session owns the record. Write supporting entries first, then update NOW before replying.

| File | Record |
| --- | --- |
| NOW.md | Goal, stage, revision, active sorted backlog, current commitment, last event, risk, next check and owner |
| IDEAS.md | Proposal or parked backlog option, status and reason to revisit |
| DECISIONS.md | ID, source, choice, rationale, dependencies and corrections |
| EVIDENCE.md | Claim, scope, test, observed result, counterexample and artifact |

Recheck dependencies after a reversal. If a save fails, flag the stale revision and show the current checkpoint when allowed.

## Observer

Start one persistent linked observer session before dispatching work and keep it active across turns, detours and worker handoffs.

### Spawn natively to the host

Discover and use the current host's native session-spawning or subagent mechanism. Prefer one persistent, messageable session over throwaway one-shot calls:

- **Antigravity** — Launch a persistent subagent with `invoke_subagent`, keep its `conversationId`, and send turn updates via `send_message` (or point it at the session's `transcript.jsonl`). Use `swarm` only inside an active `/swarm`.
- **Claude Code** — Launch a persistent subagent with the `Agent` tool (keep its agent ID) and continue it across turns with `resume` or `SendMessage`.
- **Codex** — Launch a persistent agent with `spawn_agent` (keep its agent ID) and feed each turn via `send_input`.
- **Orca** — Launch a linked session/worker with `orca orchestration worker-start --environment local --worktree current --agent <agent> --spec <observer brief>` and feed updates with `orca orchestration send` (or read live sessions with `orca agent read` / `orca search`).
- **Paseo** — Create a linked agent with `create_agent` (keeping `{ serverId, agentId }`) and feed it with `send_agent_prompt`.
- **Other hosts (Gemini CLI, Cursor, OpenCode, etc.)** — Inspect available tools for any native persistent subagent, linked chat or background worker API. If the host only offers one-shot subagents, pass the session record (`NOW.md`, `DECISIONS.md`, `EVIDENCE.md`) and latest turn diff on each invocation.

If the host exposes live session or event feeds, subscribe the observer directly. Otherwise, the main session feeds the observer each turn's user message, assistant plan/reply, checklist callouts, decision edits and worker results (or points it at the live transcript). Only disclose a limitation if the host cannot run linked sessions or subagents at all.

### What the observer MUST catch

- **Pointing and calling failures (grave offense)** — Audit every turn, draft and worker report against the mandatory instructions and checklists. Every applicable instruction, checklist category and item must be explicitly acknowledged: applied with evidence, or skipped with a brief concrete reason. Any silent skip, vague placeholder or unacknowledged instruction is a **grave offense** — flag it immediately with the exact omitted item/category, source turn and revision.
- **Session drift** — Flag missed decisions, reversals, unsupported claims, scope creep and stale worker output with source turn and revision.
- **Boundaries** — The observer never edits the session record or directs workers itself. The main session validates each alert against the latest instruction, rejects stale alerts and keeps replies responsive.
- **Lifecycle** — Stop on user request or session end. On resume or reconnect, restore the checkpoint and replay missed turns before restarting dependent workers.
