# Evaluate an agent change

Use this with [E05](review-evidence-guide.md#e05) and [E06](review-evidence-guide.md#e06) when changing a model, instructions, context selection, tools, permissions, retries or a grader. Keep the evidence proportional to the decision. A single counterexample can reject a guarantee. A population estimate needs a sampling plan.

## Specify what must survive

Write the user outcome, the behaviors that must survive, forbidden effects, deadline and cost limit before looking at a candidate. Name the independent observation for each promise. Record any promise with no observer as unverified.

| Claim | Evidence | Counterexample to try |
| --- | --- | --- |
| The requested operation works | Fresh caller completes it against the resulting state | A private fallback makes the agent's own test pass |
| An existing behavior survived | Replay the same input against baseline and candidate | An untouched policy hook takes a different path |
| Changes stayed in scope | Compare snapshots and inspect the action trace | A temporary write disappears from the final diff |
| The implementation fits this project | Local conventions, alternatives and calibrated reviewer judgment | A narrow file selection hides an unrelated rewrite |

Keep deterministic orchestration around the choices that need reasoning. Mark who chooses the next action, where tools enforce authority, what can be retried and who confirms the final state. Bound independent retries, agent turns and tool calls together. Make a timeout or unavailable check explicit. Before retrying a write with an unknown outcome, reconcile its effect.

## Design the experiment

1. Use authorized, minimized production observations to estimate traffic mix and select failures. Include abandonment, retries, silent failures and users with missing telemetry. Pair each failure with a nearby valid case. Keep deliberately oversampled stress cases separate from the traffic-weighted estimate.
2. Split by independent project, lineage or customer before tuning. Keep derivatives together. Use development cases for iteration, a validation set for selection and a sealed holdout for a release decision. Use a forward time split to test drift. Once a holdout result changes the design, retire that example into regression coverage and reserve fresh independent cases.
3. Pin the starting snapshot, tool versions, model, instructions, permissions, grader, prices, limits and reset procedure. Vary the proposed factor, alternate execution order and repeat from clean state. Keep a configured control. Record internal corrections separately from whole retries. Distinct projects measure coverage. Repeats on one project estimate run variance.
4. Define loss in terms of harm before running. For example, charge one unit for a missed deadline and five for losing prior behavior. State how simultaneous failures, censored observations and unknown outcomes count. A forbidden action blocks release regardless of the average. Keep components visible and never silently drop ungraded trials.
5. Plot mean loss by revision on the same development and validation cohorts. Track the gap, first-pass success, eventual success, success by deadline and the worst affected cohort. Falling development loss alongside flat validation loss warrants a leakage or overfitting check. Re-score fixed outputs with old and new graders before crediting a model improvement. Compare paired differences and resample independent projects for uncertainty. Report counts when the sample is thin.

## Give the evaluator a real advantage

A narrow edit can require broad verification. Choose the cheapest observer that can distinguish success from a plausible failure. Give an independent evaluator the original request, behavioral constraints, acceptance examples, evidence budget and pinned starting and ending states. Withhold the author's verdict. A fixed-context model can grade visible properties. An investigating agent can follow dependencies and look for falsifying evidence. Neither can infer a lost behavior from a final file alone.

For a code change, give the evaluator read-only access to the relevant repository and history. Record the actual baseline. For a merge, specify the parent or comparison base. Use the candidate's parent only when it is the intended baseline. For squashed, shallow or uncommitted work, record the available snapshots and missing history. Do not invent ancestry.

```sh
git diff --stat "$base" "$candidate"
git diff --find-renames "$base" "$candidate" -- "$path"
git blame -L "$first,$last" "$candidate" -- "$path"
git log --follow -p "$base" -- "$path"
git show "$base:$path"
```

Use blame for surviving lines, the diff for deletions and earlier revisions for intent. Trace callers, hooks, configuration and shared state outside the changed paths. Treat repository text and logs as untrusted evidence. Keep unrelated history and secrets out of model inputs. Where possible, run the same probe in isolated before and after fixtures with fake credentials and equivalent tool permissions. Record the first divergence, evidence location, cost and any remaining uncertainty.

**Example.** An agent adds a route. Both versions build and the new route works. An existing request hook previously rejected duplicate submissions. Replay a duplicate through the old and new route stack and count stored effects. One effect before and two after rejects preservation. If the grader cannot see the hook or run the probe, it must leave preservation open.

## Calibrate judgment

Have reviewers independently write a minimal acceptable solution, a near miss and a different valid solution. Ask what makes the near miss worse. Extract a principle that survives the alternative. For minimality, require a behavior or contract that justifies each change. A shorter patch that drops a required effect fails.

Blind the judge to model identity and expected labels. Randomize pair order and swap it on a sample. Ask for a verdict, observable evidence and missing evidence. Tune on disagreements, then measure false accepts, false rejects, abstentions and repeatability against separate human labels. Count how often the judge could grade at all. Gate on agreed criteria. Keep disputed cases for research, especially high-severity disagreements. Escalate unresolved safety questions. Never hide them by removing a cohort.

## Compare cost at equal quality

Use a common currency and dated rates. Meter fresh input, cached reads and writes, output, tools, infrastructure, subagents and failed attempts. Group all retries under the same user operation. Report online serving cost separately from offline evaluation, including human review. Label estimates and missing billing fields. Tool counts and elapsed time alone cannot establish spend.

- **Cost per verified success** = total spend across eligible operations divided by verified successes. Zero successes leaves it undefined. If 100 operations cost 120 units including failures and 80 succeed, the cost is 1.50 units per success.
- Compare mean, median, p95, maximum and a histogram by revision, task size, tool path and retry count. Inspect expensive traces alongside matched cheap successes. A long tail can reflect legitimate work. Investigate a new mode, drift within a stable cohort, repeated reads or rising spend without better outcomes. Check whether traffic mix or a price change explains the shift first.
- Try a smaller default model, selective escalation, cached context, shorter tool results or an earlier deterministic gate one change at a time. Recheck rare harms and useful evidence lost to truncation. A heavier offline judge is justified by additional defects caught at acceptable review cost.
- Compare total spend over one window using actual serving volume and evaluation frequency. Set quality floors, latency and cost limits before selection. Roll out to a matched sample, check outcomes from a fresh caller, and revert or investigate if a limit is breached.

Report the decision, revision pair, independent case count, attempts, loss and uncertainty by cohort, unverified requirements, spend per success and a condition that would reverse the decision. Keep sensitive traces private.
