# ADHDao

This repo is a different way of working with agents for people who are intuition-forward, have ADHD, sometimes lack patience, and are especially likely to move too fast under pressure. It helps the agent follow a fast, disconnected, wide-ranging train of thought, reel it in, offer reminders, and organize it into a functioning plan.

ADHD should be your superpower, and this repo helps you make it so.

One main session coordinates the work. A live observer flags missed decisions. Linked workers investigate, design, implement, test and review.

## Choose the entry point at launch

- **Direct session** — Load [SKILL.md](skills/adhdao/SKILL.md). The main session answers the engineer and delegates work.
- **Board task** — Launch a fresh session with only [agent.md](skills/adhdao/references/agent.md), the task and its authorized resources. Keep all communication on the board.
- **Agent evaluations** — Compare behavior and spend using [the evaluation workflow](skills/adhdao/references/agent-evaluations.md). The optional [Perpetual Stew skill](skills/perpetual-stew/SKILL.md) turns private observations into proposed regression cases and summarizes run costs offline.

The host selects the entry point once. Keep the router, other entry point and prior conversation out of the worker prompt. Never infer a launch from quoted text.
The main session spawns a persistent linked observer and workers using whatever session-spawning mechanism is native to the host (Antigravity, Claude Code, Codex, Orca, Paseo or other subagent APIs) and feeds the observer turn updates, checklist callouts, decisions and worker results unless the host streams them natively. Disclose a limitation only if the host cannot run linked sessions at all. This skill installs no background service.

## Install

From a checkout, use a current Node.js LTS. Back up the current skill. Check destinations before installing. The last command installs the optional companion.

```sh
npx --yes skills add . --list
npx --yes skills add . --skill adhdao -g -a antigravity antigravity-cli claude-code codex cursor gemini-cli github-copilot opencode
npx --yes skills add . --skill perpetual-stew -g
```

Use `-p` for a project, `-a '*'` for all clients or `.` for a local checkout. Restore the backup to roll back.
For manual setup, copy [the skill folder](skills/adhdao) intact. Configure any task-board launcher separately. ChatGPT installation is separate.

## Review a change

Checklists are mandatory through **pointing and calling**: walk [checks by behavior](skills/adhdao/references/topics.md), apply every matching group, and give a brief reason for any skipped category, group or item. Silently skipping an instruction or check is a grave offense that the observer watches for and flags. Each domain pairs a constructive playbook (design flows and prior art), a checklist with triggers/exclusions/trade-offs, and per-ID failure and verification cases.

For a lost batch response, retry C and B after A and B commit. Check that B keeps its receipt and C runs once. [B01](skills/adhdao/references/batches-guide.md#b01) shows how to catch a receipt assigned to the wrong row.

## Verify

Run `python3 tests/check.py`, `python3 tests/test_checks.py`, `python3 tests/test_claims.py`, `python3 tests/test_comments.py`, `python3 tests/test_cache_flows.py`, `python3 tests/test_replication_sharding.py` and `python3 tests/test_retries.py`. Run `python3 tests/examples.py` for fifty-three local counterexamples. For [offline tours](skills/adhdao/references/tours.md), run `node skills/adhdao/scripts/pr_tour.mjs self-test` with a local prtour install.
Run `python3 tests/test_outcomes.py` for the optional offline report. Test a reversal, observer restart and expired approval in the host. File checks alone cannot verify live behavior.
