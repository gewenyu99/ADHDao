# Evidence and release

Open an ID for the case and verification steps.

## Async results

Use when one request can supersede another in a view or shared store. Skip independent commands whose effects must both persist.

**Trade-off.** Cancellation saves work. A late callback still needs to prove it owns publication.

- [ ] [E01 · Settle the older request](review-evidence-guide.md#e01) — Start A then B. Finish A while B waits. B’s loading indicator must stay visible.

## Map a lifecycle

Use when flags, callbacks or persisted status govern legal transitions. Skip independent values without transition rules.

**Trade-off.** An explicit state table adds maintenance and exposes missing exits.

- [ ] [E02 · Test an illegal transition](review-evidence-guide.md#e02) — Cancel an upload, then deliver a late success. Check both the visible state and stored revision.

## Claims and benchmarks

Use when a proposed implementation claims equivalence or faster execution. Skip changes without a behavioral or performance claim.

**Trade-off.** A faster implementation can return the right values while silently changing what the caller owns.

- [ ] [E03 · Check the original input](review-evidence-guide.md#e03) — Sort a copy of [2, 10, 1]. Check numeric order and the caller’s original array.
- [ ] [E04 · Compare equal work](review-evidence-guide.md#e04) — Run both versions on identical inputs and limits. Reject faster results that skip work.

## Agent evaluations

Use when a model, instruction, tool or installer changes actions. Skip purely deterministic execution without a model decision.

**Trade-off.** More repeats estimate variance. More distinct projects test generality. Neither excuses a forbidden action.

- [ ] [E05 · Inspect agent effects](review-evidence-guide.md#e05) — Run on an empty fixture and a configured control. Verify both from a fresh caller and inspect the action trace.
- [ ] [E06 · Reserve unseen projects](review-evidence-guide.md#e06) — Keep projects out of prompt tuning. Compare one change under equal tools, budgets and trials.

## Staged releases

Use when behavior changes under a rollout, flag or regional cutover. Skip editorial changes without runtime effects.

**Trade-off.** A flag can stop new writes faster than a rollback. Existing data and jobs still need a compatible reader.

- [ ] [E07 · Compare canary risk](review-evidence-guide.md#e07) — Compare attempts and failures within matched cohorts over the same time window. Hold if traffic is insufficient.
- [ ] [E08 · Disable after writing](review-evidence-guide.md#e08) — Exercise on, off and flag lookup failure with new rows and pending jobs. Confirm recovery from completed outputs.

## Restore a region

Use when two sites can acknowledge writes or one can take over. Skip single-site behavior with no failover.

**Trade-off.** A single writer simplifies arbitration but adds failover time.

- [ ] [E09 · Rejoin a region](review-evidence-guide.md#e09) — Isolate two regions. Submit the same operation through each. Reconnect and count outcomes by ID.

## Build inputs

Use when the build, CI or installer fetches executable inputs. Skip unchanged builds and declarations that only describe compatibility.

**Trade-off.** Immutable pins make yesterday’s build repeatable. They also need an update owner.

- [ ] [E10 · Rebuild from pins](review-evidence-guide.md#e10) — Build twice from clean caches. Compare resolved inputs and make a changed fixture checksum fail.
- [ ] [E11 · Exercise a pin update](review-evidence-guide.md#e11) — Simulate a routine update and an urgent fix. Verify both reach the tested artifact.

## Duplicate rules

Use when a change adds logic that another path already decides. Skip code with a single caller and rule.

**Trade-off.** Sharing a rule couples its callers. Copies drift apart silently.

- [ ] [E12 · Change one copy](review-evidence-guide.md#e12) — Find every place that decides the same rule. Feed the boundary value to each. All must agree.

## Keyboard and assistive use

Use when a view adds or changes controls, focus, dialogs or status messages. Skip changes with no interactive or announced content.

**Trade-off.** Native controls limit styling and bring tested keyboard behavior.

- [ ] [E13 · Finish without a mouse](review-evidence-guide.md#e13) — Complete the task by keyboard with a screen reader on. Focus stays visible, returns after a dialog and every result is announced.

## Backup recovery

Use when stored data, its schema or its backup changes. Skip data that can be rebuilt from another source.

**Trade-off.** Frequent restores cost time and storage. An untested backup may be unusable.

- [ ] [E14 · Restore the backup](review-evidence-guide.md#e14) — Restore the latest backup into an empty environment. Compare it with the source and measure time and lost writes.

## Alerts

Use when a change adds a failure that someone must notice. Skip failures the caller sees and handles at once.

**Trade-off.** Sensitive alerts find problems early and wake people for noise.

- [ ] [E15 · Fire the alert](review-evidence-guide.md#e15) — Cause the failure in a safe environment. The named owner must receive an alert that leads to the failing operation.

## Agent handoffs

Use when agents pass work, evidence or tool output to each other. Skip one agent finishing work with no recorded result.

**Trade-off.** Separate contexts expose mistakes and cost repeated reading.

- [ ] [E16 · Isolate the verifier](review-evidence-guide.md#e16) — Give a verifier the goal, revision and criteria without the author’s conclusion. Plant one known fault. It must find the fault.
- [ ] [E17 · Cut the tool output](review-evidence-guide.md#e17) — Put the decisive line past the output limit. The agent must notice the cut and read the rest.
- [ ] [E18 · Expire old evidence](review-evidence-guide.md#e18) — Edit a file that a passing result depends on. That result must reopen while an unrelated one stands.
