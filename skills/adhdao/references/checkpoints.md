# Check decisions

Verify the [goal](intent.md) first. Resolve facts from code, traces and tests yourself; surface unresolved trade-offs with concrete defaults. Pause only work that depends on an open choice.
At a state change or handoff, carry [G34](guarantees-guide.md#g34) from the design through the failure test, alert and recovery plan. Recheck it when an owner, acknowledgement, retention period or fallback changes. Where a reader needs current data, check [S06](shared-state-guide.md#s06) against the source.

| Stage | Check |
| --- | --- |
| What else? | Look beyond the current issue and happy path. Find a missed user, assumption or failure across load/hot keys, concurrent writers, bulk fan-out, post-commit crashes, slowdowns/livelocks, dependency outages, abuse/eviction, staleness bounds, live compatibility, mutation bypasses and coherence signals. |
| Design | Define success, unacceptable harm, tolerable delay and the simplest alternative. |
| Build | Reproduce the failure. Specify the smallest change, test, signal and fallback. |
| Finish | Compare results with the promise. Prove deterministic fault tests fail on broken code, and check old callers, delayed effects, recovery and production coherence signals. |
| Release | Confirm authorization, exposure limits, stop conditions and rollback. |

## Before building

For an invite, decide which event counts as success. Saving the invite, accepting the email and delivering it happen separately.
Lose the provider reply after a send. Check whether a retry can send twice.
Set an alert for the oldest unsent invite ([L12](delivery-guide.md#l12)). Confirm the delay limit before rollout.

## Before finishing

Stop the worker after saving an invite. Verify the pending state and alert.
Disable the new worker. Check whether the fallback drains outstanding invites without duplicates.
