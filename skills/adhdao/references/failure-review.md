# Test recovery

## Define success

State who needs what result, under which conditions and by when. Set a limit for loss, delay and staleness.
Track the reply, committed state and external effect separately. Give the operation a stable identity.
Classify each harm as forbidden, bounded, accepted or undecided. Record the owner and recovery deadline.
For each limit, specify a test, an independent signal and the action to take if it fails.

## Interrupt the operation

1. Trace a normal request through each owner, wait and commit. Include the oldest supported caller.
2. Fail before commit, after commit but before acknowledgement, and during recovery. Remove the caller.
3. Race two writers. Reorder delivery, cancel mid-flight, revoke access and retry across versions.
4. Overload a dependency. Check deadlines, retry limits, tenant isolation and spare drain capacity. Use [overload checks](diagnosis.md) N08–N14.
5. Verify completion or bounded escalation. Restart recovery and check for lost or repeated effects.

Prioritize irreversible harm and silent failures. Record untested risks.

## Verify the fix

- **Test** the old failure and a control. Force the schedule. Compare replies, stored state and external effects.
- **Measure** success over all eligible operations. Include timeouts and missing jobs. Show failed / eligible counts by cohort, because the cohort with most failures may not be the one most at risk. Inject a known failure to test detection. For events, stop the relay and one consumer separately ([L12](delivery-guide.md#l12), [L13](delivery-guide.md#l13)).
- **Release** only with approval. Start small. Compare matched cohorts over a full window. Hold if evidence is incomplete.
- **Recover** on a forbidden outcome. Stop exposure. Roll back only if old code can read new data. Otherwise repair forward and reconcile. After an incident, [prove recovery](incidents.md) in the original cohort.

## Race two invitations

Assume one pending invite per team and recipient.

| Fault | Test | Response |
| --- | --- | --- |
| Two admins submit | Pause both after lookup. Commit together. Repeat with one rollback and with different teams. | Stop on duplicate pending rows in one team. Protect existing links. |
| A worker dies after commit | Restart without another click. Check pending age and dispatch records. | Hold expansion until overdue work drains. |
| The provider loses its reply | Simulate both a sent and an unsent email. Check the provider key and status. | Pause unsafe retries. Assign unresolved sends to an owner. |

If the provider cannot distinguish outcomes, record the trade-off between duplicate and missed email before retrying.
