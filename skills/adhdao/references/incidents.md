# Work an incident

Protect affected users first, within your authority. When more than one responder is available, name one person or agent to own mitigation and give them no diagnosis role. They can roll back while others study the saved evidence. Containment never waits for an agreed cause or a full set of reviewers.
Save evidence before a restart or rollback when that is safe. Record which observations came before mitigation and which came after.
Use [N02](diagnosis-guide.md#n02) for the matched pair. Keep three answers apart: how many failed, who is most at risk and what caused it.

## Find what changed at onset

Mark the last known good result and the first bad one in the same time zone. Record detection time separately. Compare with a similar healthy interval.

| Look at | Compare before and after |
| --- | --- |
| Deploys | Build serving the request, rollout wave, client version, flags, experiments, configuration, credentials, schema and migrations |
| Workload | Volume, concurrency, retries, payload size and type, skew, scheduled jobs, backfills, imports and unusual tenants |
| Exhausted resources | Disk bytes and inodes, log growth and rotation, memory, file descriptors, threads, connection pools, locks, queue age and provider quotas |
| Environment | Region, host, shard, routing, failover, dependency changes and latency |
| Telemetry itself | Alert rules, sampling, collector health, dropped data, clock skew and changed denominators ([E15](review-evidence-guide.md#e15)) |

A limit can be crossed with no deploy. Logs may grow for weeks and then fill one volume. Check that the failing process writes there. Compare free space and write failures with a matched host. Check whether errors began before or after the volume filled. A full but unrelated volume is weak evidence.
Separate the trigger, the failure mechanism and the contributing conditions.

## Measure who is affected

Define the failed user outcome, the eligible operations, the window and the baseline. Count failed operations, eligible operations and affected customers. Include timeouts. Count attempts and logical operations separately.
Split by likely cohorts first: endpoint, version, region, tenant or plan, shard, payload, client, flag and concurrency. Include unaffected peers.

| Cohort | Failed / eligible uploads | Share of all failures | Failure rate |
| --- | --- | --- | --- |
| A | 90 / 9,800 | 90% | 0.92% |
| B | 10 / 200 | 10% | 5% |

A ranks first by failures. B ranks first by risk, at about 5.4 times A's rate. Show both, because they can call for different actions. Neither ranking names a cause.
Compare each rate with that cohort's normal rate and a healthy peer. Small counts leave wide uncertainty ([E07](review-evidence-guide.md#e07)).

Now suppose a new build fails 100 of 200 uploads and the old build fails 0 of 9,800. The overall rate is 1%. If only the new build receives large files, build and size are confounded. Compare sizes within each build and builds within each size. Mark empty cells unknown. If needed, safely replay the same sanitized inputs on both builds under matched load. Contain the exposed cohort if warranted and keep the cause open.

If you have only selected failures, make claims only about that sample. Ask for eligible counts and matched successes before ranking risk.

## Compare one failure with one success

Pick comparable requests from the same interval. Match endpoint, payload class and load. Vary the suspected factor where possible.
Join spans and logs by trace and parent span ID. Follow the operation ID across retries and async jobs. Separate admission, scheduling, connection checkout, retries, remote work and response handling. Never add overlapping parent and child times.
Follow the critical path, the chain of work and waits that sets the total time ([C07](capacity-guide.md#c07)). Where a trace stops at a service or queue boundary, check that the trace context crossed it before reading the gap as idle time. For a slow remote call or a timeout, [locate the delay](diagnosis-guide.md#n07).

A 1,980 ms conversion span may hold 1,750 ms of waiting for a connection. Only 230 ms remains for everything else. Check pool occupancy and the healthy trace before blaming the conversion code. A 400 ms audit call that runs beside that wait and ends first is off the critical path. Speeding it up alone would not shorten this request.
A failed child span may be recovered by a retry. Connect it to the final failure before calling it the cause.

Check who selected the traces, which filters applied and which spans were dropped. Several traces may be retries of one operation. Head sampling can miss rare failures. Tail sampling can favor errors and slow requests. A missing span may mean broken instrumentation, so test the probe on a known request.
Selected pairs test mechanisms. Take rates from separately measured traffic or validated sampling weights.

## Put identifiers in the right store

| Store | Keep | Watch |
| --- | --- | --- |
| Metric labels | Route template, status class, region and bounded size bucket | Each distinct combination can create a series. A request ID can create one per request. |
| Traces, structured logs or events | A permitted correlation ID for targeted joins | Bytes ingested, indexing, retention, scan cost and memory for grouping |

An event property need not create a metric series. Turning it into a metric dimension can bring that cost back. Estimate combinations and churn from real traffic.
Allowlist and redact fields ([X09](access-guide.md#x09)). A flexible schema does not justify storing full payloads. Before adding or removing a dimension, run one representative query with it and without it on the same traffic sample, such as failures by route and region over one hour. Compare the answer, the bytes stored and the query cost. If you drop the dimension, start from a failure count and reach one known failed request through a permitted ID in traces or logs. Confirm that alerts still fire.

## Separate three roles

When delegation is available and authorized, give each role to a different agent. The lead may arbitrate if it has argued neither side. These roles grant no authority to change production.

| Role | Work | Return |
| --- | --- | --- |
| Investigator | Explain what changed and how it could cause the harm. Rank plausible causes. | For each claim, give the mechanism, evidence, predicted result on the control and an observation that would refute it. |
| Independent challenger | Look for counterexamples, confounders, selection bias, missing measurements and rival mechanisms. | For each claim, give the strongest contradiction or failed attempt to disprove it. State what survives. Never invent objections. |
| Arbiter | Read the raw evidence. Check each claim against the scope and the control. | Rule supported, contradicted or open. Name the strongest rival, the next safe test and its owner. Report containment and recovery separately. |

1. Give the investigator and challenger the same sanitized facts, known gaps, scope and time limit. Name the environment and every revision serving traffic. Mark observations apart from reports and guesses.
2. Run both in parallel. Withhold each first report from the other ([E16](review-evidence-guide.md#e16)).
3. Give the challenger the investigator's claims for one targeted rebuttal.
4. Give the arbiter both reports, the observations the other two received and the raw evidence each report cites. A summary in a report does not replace them.
5. Record the ruling, links to its evidence, the next probe and its owner in the session record or task board already in use. For example: build link supported, cause open, next replay the large files on the old build.

The arbiter rules from evidence, never by vote, rank, confidence or a blend of both accounts. Two agents agreeing on one biased sample is still one observation. If two explanations predict the same evidence, leave the cause open. Keep the dissent and name the cheapest safe test that separates them. Reopen only claims that new evidence affects.

If delegation is unavailable or a role is missing, say so. Work through the roles in separate passes and label the result as not independently reviewed.

## Copy the request

Send this to the investigator and the challenger. Fill the brackets.

> For [operation] in [environment] during [window], give failed / eligible counts by cohort and by each revision serving traffic, with each cohort's baseline and a healthy peer. State whether you count attempts or logical operations. List what changed at onset: deploys, workload, exhausted resources and the telemetry itself. Include one failing trace and one matched success. State what was held constant, what differed and how the sample was selected. Report failure volume, failure risk and causal evidence separately. If denominators or matched successes are missing, limit claims to the sample, ask for controls and name the next observation that would close the gap.

Add this line when a remote call is slow or times out.

> Time the affected call from its caller, compare it with the matched success and name any interval nobody measured. Say who set the timer that expired, what it covered and which work finished, is still running or is safe to repeat.

Add this line for the challenger.

> Try to reverse the ranking using eligible counts. Check for sampling bias, retries counted twice and confounded changes. State which claims survive and what would refute them.

The arbiter narrows any population claim that the evidence cannot support. A missing control limits the conclusion. It does not delay containment.

## Prove recovery

A known cause does not prove recovery, and recovery does not prove the cause.

- Before a rollback, check that old code can read new rows, schemas and queued messages.
- Recheck the original cohort on the original path. Confirm that relevant traffic arrived and succeeded within its deadline.
- Check retry traffic, oldest pending age and completion of work accepted earlier.
- Confirm that the exhausted resource has room and that its growth is controlled.
- Stop new corruption first. Then find and repair old records without overwriting later valid changes.
- Remove temporary probes. Use [release and recovery checks](failure-review.md) before expanding again.

## Test the process

Give the roles the build and file-size case above. They should support the link to the build and leave its causal role open.
Then supply a matched replay where large files fail on both builds and small files pass on both. The arbiter should withdraw the build-only explanation for that replay and keep the exact mechanism open. Check the original path before applying the result to the incident.
