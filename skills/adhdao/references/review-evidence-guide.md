# Evidence and release · Cases

[Short checks](review-evidence.md) · [Playbook](review-evidence-playbook.md)

- [E01 · Async results](#e01)
- [E02 · Map a lifecycle](#e02)
- [E03–E04 · Claims and benchmarks](#e03)
- [E05–E06 · Agent evaluations](#e05)
- [E07–E08 · Staged releases](#e07)
- [E09 · Restore a region](#e09)
- [E10–E11 · Build inputs](#e10)
- [E12 · Duplicate rules](#e12)
- [E13 · Keyboard and assistive use](#e13)
- [E14 · Backup recovery](#e14)
- [E15 · Alerts](#e15)
- [E16–E18 · Agent handoffs](#e16)

## E01

**Settle the older request.** Ignoring stale data in the success handler still leaves a stale error handler or cleanup block free to clear loading state.

**Verification.** Drive two promises explicitly. Resolve and reject A in separate runs while B waits. Then let B fail. Repeat with B settling first. Await both handlers. Compare result, error and loading state at each step. Repeat across two views if the store is shared.

## E02

**Test an illegal transition.** Three flags for loading, error and success admit combinations the product never intended. A guard on one button misses timers and background events.

**Verification.** Write a table of state, event, guard, next state, visible result, effect and owner. For each nonterminal state exercise a timeout or exit. Send an out-of-order event through every writer and verify rejection or the defined recovery.

## E03

**Check the original input.** Text sorting places 10 before 2. Sorting the input in place can return the right sequence while undoing the caller’s original order.

**Verification.** Write expected output independently. Retain an alias to the input and compare after return. Test repeated values and any required identity guarantee. Keep the assertions active for every benchmark variant.

## E04

**Compare equal work.** A faster parser can drop invalid rows without reporting them. A queue can shorten acceptance while delaying completion.

**Verification.** Pin environment and workload. Keep one representative workload out of tuning, for the final comparison only. Check outputs and side effects first. Measure the limiting path, peak resources and end-to-end time. Alternate run order. Report variability, the resource that got worse and the threshold that would change the choice.

## E05

**Inspect agent effects.** An installer can overwrite a working setup and restore it before the final diff. A model can claim success because its own test used a private fallback.

**Verification.** Define permitted paths and forbidden actions before the run. Use disposable projects, fake credentials and independent enforcement. Check actions, final files and the actual consuming client. A forbidden effect fails the run even if the output works.

## E06

**Reserve unseen projects.** Ten successes on one repository measure repeatability on one example. One framework can fail every time under a good average.

**Verification.** Pair runs by fixture and settings. Report distinct projects, attempts, failure types, time and cost by framework. On the held-out set trace the first divergence to the fixture, tool or model. Reserve fresh projects after tuning.

## E07

**Compare canary risk.** A canary with 4 failures in 200 attempts and a control with 10 in 1,000 differ by one percentage point and a factor of two. The ratio alone says little about uncertainty.

**Verification.** Predeclare sample, observation window, stop rule and owner. Check traffic mix and delayed effects. Show counts, absolute change and ratio when defined. If the baseline is zero, report counts without inventing a ratio. Rank cohorts by failures and by rate separately ([example](incidents.md)).

## E08

**Disable after writing.** A reverted web handler may stop creating incompatible rows while a new worker continues to consume them. A flat error rate can hide abandoned work.

**Verification.** Rehearse a safe stop in a fixture. Check old readers, delayed messages and secondary consumers. Compare accepted IDs, oldest age and latency after switching. Delay destructive cleanup until rollback ends.

## E09

**Rejoin a region.** Two frontends sharing a writer and two independent authorities have different failure cases. An old primary can resume with a stale view after cutover.

**Verification.** Map authority and fencing per key. Rehearse failover during schema expansion, backfill and first new writes. Test old links and delayed replication. Rejoin the previous writer. Bound lost or duplicate effects and divergence time before resuming.

## E10

**Rebuild from pins.** A locked app can still run a floating package manager, CI action, base image or download hidden in a script. Two builds from one commit can diverge.

**Verification.** Inventory each fetched input, publisher and execution site. Resolve exact versions and available registry integrity values. Enforce frozen installs in CI and packaging. Use a disposable mismatched fixture to check rejection before execution.

## E11

**Exercise a pin update.** An immutable reference can continue supplying an affected build after the maintainer publishes a fix. An emergency bypass can also skip validation.

**Verification.** Assign an update owner, normal delay and urgent path. Check current advisories against resolved inputs. Rebuild, rerun compatibility checks, compare the deployed manifest and verify the fallback artifact is still acceptable.

## E12

**Change one copy.** A limit fixed in the API can remain wrong in the importer or the client. Tests of the changed path still pass.

**Verification.** Search for the constant, the message and the behavior. Run one boundary case through each entry point. Break the shared rule once and confirm that every path fails. Record why any separate copy is meant to differ.

## E13

**Finish without a mouse.** A clickable element can work by mouse and be unreachable by keyboard. A late result can also change the page without telling a screen reader.

**Verification.** Walk the flow forward and back by keyboard. Open and dismiss each dialog. Check the name, role and state of each control in the accessibility tree. Trigger an error and a delayed success and check both are announced.

## E14

**Restore the backup.** A backup job can succeed while omitting a table, a key or a permission. A restore can also bring back data the owner erased.

**Verification.** Restore with only the documented steps and credentials. Compare counts, constraints and sampled content. Run the application against it. Check that erased records stay erased. Compare elapsed time and the newest surviving write with the agreed limits.

## E15

**Fire the alert.** A metric can exist with no rule, and a rule can point to a retired channel. Missing data often reads as healthy.

**Verification.** Inject the failure, then stop the metric entirely. Time each alert to its recipient. Follow its link to one failing trace. Restore service and confirm that the alert clears. A healthy control must stay silent. When errors jump or vanish, check for changed rules, sampling, collectors and denominators before trusting the graph.

## E16

**Isolate the verifier.** A verifier that reads the author’s summary tends to confirm it. A shared session can carry that summary without anyone sending it.

**Verification.** Inspect the full input of the verifier, including inherited history and shared notes. Compare a faulty revision with a correct control. Confirm from the trace that it ran its own check on the pinned revision.

## E17

**Cut the tool output.** A shortened result looks complete. An agent can report no matches when the match was in the omitted part.

**Verification.** Return output just under and just over the limit with the failure on the last line. Check that the cut is marked, the full output remains reachable and the conclusion changes. Test a saved file and a pipe.

## E18

**Expire old evidence.** A result can outlive the code, fixture or requirement that it tested. Reopening everything hides the few checks that matter.

**Verification.** Pin two results to different files. Change one file, then the fixture, then the requirement. Check which results reopen each time. An edit with unknown reach must reopen both. Completion must fail until the reopened check runs again.
