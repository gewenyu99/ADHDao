# Review once, with proof

## Separate the work

Give each worker one activity: specify, investigate, design, implement, verify, review or reproduce. Checks from any topic may apply.
Hand over the goal, revision, limits, matching checks and evidence links. Leave out the author's conclusions.
A verifier may run tests. It may not repair the change or rewrite the acceptance criteria. A failure returns to the author as one bounded task.
If one session must do both, mark the result as not independently verified.

## Move findings through three stages

| Stage | Entry condition | Record |
| --- | --- | --- |
| Candidate | A plausible trigger and consequence | Every lead, including the ones later dropped |
| Reproduced | A run shows the wrong result on the pinned revision | Revision, setup, steps, expected result, actual result and evidence |
| Reported | The root cause is not already listed | One entry per root cause |

List leads that were not reproduced separately. Never call them confirmed.
Count what enters and leaves each stage. Note missed bugs and false alarms when they surface.

## Stop

Review the agreed scope once. After a fix, rerun its reproduction and the checks beside it. Then stop.
Reopen only the results that the change could affect. If the effect is unclear, say so and rerun them.

## Write code that explains itself

Add no code comments. An urge to explain a line suggests a hack. Redesign it with names, types, explicit state and simple control flow.
Keep directives that tools need, licence headers and required API documentation. Leave existing comments alone unless the task covers them.
Put invariants in code and tests. Record design reasons in a separate document.

Run `git diff HEAD -U1000000 | python3 scripts/comments.py` to list added comments in Python, JavaScript, TypeScript, shell, SQL, Swift and CSS, staged or not. Untracked files need `git add` or `git add -N` first. It exits 1 when it finds any and 2 when it cannot read the diff, and names source files it did not check.
It reads lines, not grammar, so short context, multi-line or mixed JSX text, nested f-string quotes and multi-line SQL `$$` text can mislead it. It lists API doc comments, but skips docstrings, comments moved within the diff, any text after a directive or inside a licence header, and cases it cannot tell apart.

## Pin claims to code

Record each claim about code with its repository, full commit ID, file paths and a command that verifies it:

```json
[{"claim": "Retries stop after five attempts", "repo": "/path/to/repo", "commit": "<full ID>", "paths": ["src/retry.py"], "verify": "python3 -m unittest tests.test_retry"}]
```

Run `python3 scripts/claims.py claims.json` to compare the cited files with the current checkout.
It reports `unchanged`, `changed`, `missing` or `unknown`. It never runs the verify command, Git filters or fetches.
It compares the bytes on disk with the committed bytes. If only CRLF and LF differ, the result is `unknown`.
It ignores Git attributes, so an untouched file that Git converts on checkout, such as one in Git LFS, is `changed`.
It compares contents only, so it misses changes to file mode or type, and case-only renames on a case-insensitive disk.
Treat the result as a hint. An unchanged file does not prove a claim, and a changed one does not refute it.
