# Diagnosis and overload · Playbook

Constructive workflows for wrong-value tracing, cohort triage, pool/runtime pressure diagnosis, distributed quotas and overload recovery backing [Diagnosis and overload](diagnosis.md) and [Diagnosis and overload cases](diagnosis-guide.md).

## Structured diagnosis flow

1. **Isolate the first divergence with a matched control ([N01](diagnosis-guide.md#n01), [N02](diagnosis-guide.md#n02)):**
   - For wrong values, replay boundary inputs (`missing`, `null`, `0`, `false`, empty string) end-to-end through one pinned build and record the exact layer where meaning first changes ([trace](trace.md)).
   - For production incidents varying by build or cohort, capture one matched failing request and one control request on both old and new builds before rolling back or tuning blind. Never delay urgent containment to collect them.
   - Follow [incident steps](incidents.md) to compare onset changes, count failed / eligible operations by cohort and separate the investigator, challenger and arbiter.
2. **Separate resource starvation from remote waits ([N03](diagnosis-guide.md#n03)–[N07](diagnosis-guide.md#n07)):**

| Symptom | First probe | What distinguishes the root cause |
| --- | --- | --- |
| Latency grows with page size | Load 20 rows, then 40, and count SQL and HTTP calls until the reply is sent ([N03](diagnosis-guide.md#n03)) | Repeated calls (21 -> 41) vs. one slow statement (calls stay flat, execution grows). |
| Slow page, few calls, count stays flat | Split one call into connection wait, round trip and execution ([N03](diagnosis-guide.md#n03)) | Busy pool vs. distance or result size vs. planning vs. slow or blocked statement. |
| Pool timeouts despite fast SQL | List who holds each connection, oldest first, then cancel mid-decode + fail downstream call ([N04](diagnosis-guide.md#n04)) | Leaked connection checkout vs. long hold (remote call in a transaction, unread result) vs. legitimate occupancy saturation ([C22](capacity-guide.md#c22)). |
| Slow endpoint + slow cheap health check | Probe trivial health handler alongside slow work ([N05](diagnosis-guide.md#n05)) | Event-loop / CPU / GC stall inside the process vs. remote dependency wait. |
| Memory climbs over time | Warm process, repeat identical keys, force GC ([N06](diagnosis-guide.md#n06)) | Unbounded retained cache/closure leak vs. steady-state warm working set. |
| Slow remote call, or gateway 504 with no app error | Time the call from its caller, then correlate gateway request ID to app ingress logs ([N07](diagnosis-guide.md#n07)) | Delayed before the app, queued upstream/never started vs. handler slow, or still running after proxy gave up. |

3. **Detect silent divergence beyond `200 OK` and latency ([C09](capacity-guide.md#c09), [D26](relational-design-guide.md#d26), [S04](shared-state-guide.md#s04)):**
   - A broken invalidation relay or lagging replica can return healthy `200 OK` responses at low latency while serving stale state. Pair async shadow coherence sampling on cache hits against the authoritative primary (outside the async grace window) and synthetic end-to-end time-to-revocation canaries with oldest pending outbox lag and split fenced lease-rejection counters ([S12](shared-state-guide.md#s12), [S15](shared-state-guide.md#s15)).

## Admission control, overload shedding and gradual recovery

- **Atomic shared quotas with bounded limiter failure ([N08](diagnosis-guide.md#n08), [N09](diagnosis-guide.md#n09)):** Perform token/allowance check-and-decrement atomically in one authoritative store (e.g. Redis Lua script or database conditional update) so two instances racing on the last token cannot both pass. Put a strict short timeout on the limiter itself and define an explicit fail-open vs. fail-closed policy per route (fail closed for sensitive/expensive writes, bounded local fallback for low-risk reads).
- **Bound the burst and the work in flight ([N11](diagnosis-guide.md#n11), [N12](diagnosis-guide.md#n12)):** Pick the limiter from the promise. A bucket allows its capacity plus refill, while a strict rolling limit needs the recent admission times. Add a concurrency cap, because a rate limit admits the same work when each call takes forty times longer. Return a slot only when the work has stopped.
- **Push back, then refuse ([N13](diagnosis-guide.md#n13), [N14](diagnosis-guide.md#n14)):** Bound every buffer between the source and the slow stage, including prefetch and blocked senders. Refuse or degrade the lowest-ranked work before it is accepted. Once accepted, keep it until it finishes or fails visibly.
- **Shed early and reopen gradually ([N10](diagnosis-guide.md#n10), [T12](tests-guide.md#t12)):** Reject excess load at the edge with `429`/`503` + **server-side jittered `Retry-After`** (never a fixed delay that re-synchronizes rejected clients into periodic retry waves) before internal queues and pools saturate, and enforce client exponential backoff + jitter + **retry budgets** (capping retries at +10–20% of active volume) to prevent metastable retry collapse. On dependency failure, trip a scoped circuit breaker, probe recovery with a strictly bounded half-open trickle, re-open immediately if probes fail, and ramp traffic gradually rather than unleashing a synchronized thundering herd.

## Prior art

- **PostgreSQL documentation:** *Using EXPLAIN*, *The Cumulative Statistics System*, *Transaction Isolation* and *PostgreSQL Limits* — what a measured plan leaves out, how open transactions and client waits show up, when two reads can differ and how many parameters one query takes.
- **Brendan Gregg — The USE Method:** Systematic resource triage checking Utilization, Saturation and Errors across CPU, memory, I/O and pools to separate local bottlenecks from remote waits.
- **David Yanacek (*The Amazon Builders' Library*):** *"Using Load Shedding to Avoid Overload"* — priority-based early rejection, thread/pool protection and avoiding goodput collapse under traffic spikes.
- **Betsy Beyer et al. (O'Reilly 2016):** *Site Reliability Engineering* (Chapters 21 and 22) — handling overload, graceful degradation, client-side throttling and preventing cascading failures.
- **Envoy Proxy Circuit Breaking & Adaptive Concurrency:** Scoped connection/pending-request caps, outlier detection, retry budgets and gradual traffic recovery probes.
- **Bronson, Aghayev, Charapko & Zhu (HotOS 2021):** *"Metastable Failures in Distributed Systems"* — formalizes how sustaining feedback loops (unbounded retry amplification, cold-cache miss storms, connection starvation) keep an overloaded system collapsed even after external load returns to normal.
