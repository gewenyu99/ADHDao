# Replicas and live sessions · Playbook

Constructive design flows for stateless replication, health-probe separation, graceful draining and resumable live editing backing [Replicas and live sessions](replicas.md) and [Replicas and live sessions cases](replicas-guide.md).

## Stateless replicas, probes and graceful draining

1. **Eliminate affinity dependence for correctness ([R01](replicas-guide.md#r01)–[R03](replicas-guide.md#r03)):**
   - Externalize sessions, scheduled-job leases and acknowledged state into shared durable stores so killing any replica mid-flight (`SIGKILL`) and routing the next request elsewhere preserves correctness without duplicating background timers (see also [Shared state playbook](shared-state-playbook.md)).
   - Treat sticky routing strictly as a locality optimization; prove a busy client rebalanced onto a cold replica stays correct and within per-replica headroom.
2. **Separate startup, readiness and liveness probes ([R04](replicas-guide.md#r04)–[R07](replicas-guide.md#r07)):**

| Probe | Checks | Action on failure | Pitfall to avoid |
| --- | --- | --- | --- |
| Startup | One-time boot/warmup complete | Delay liveness & readiness | Killing slow cold-start instances prematurely. |
| Readiness | Can serve traffic now | Remove from load balancer | Leaving a draining instance in rotation. |
| Liveness | Process itself is not deadlocked | Restart container | Checking a shared DB/Redis here causes fleet-wide restart storms during a dependency blip ([R05](replicas-guide.md#r05)). |

   - **Graceful shutdown sequence:** Stop readiness and begin endpoint removal in parallel with a `preStop` wait covering load-balancer/DNS propagation -> on `SIGTERM`, emit `Connection: close` / HTTP/2 `GOAWAY` so keep-alive clients stop reusing the socket -> drain in-flight requests and close pools cleanly. Size `terminationGracePeriodSeconds` as the **combined** budget (`terminationGracePeriodSeconds > preStop_wait + max_drain_time`), and keep deploy overlap capacity (`maxSurge` / `maxUnavailable`) high enough to absorb one extra failure during rollout ([R06](replicas-guide.md#r06), [R07](replicas-guide.md#r07)).

## Resumable live sessions and edit compaction

- **Decouple durable edits from ephemeral sockets ([R08](replicas-guide.md#r08), [R09](replicas-guide.md#r09)):** Persist committed edits in an authoritative ordered log separately from ephemeral presence/typing indicators so losing a WebSocket owner forces only bounded catch-up on reconnect.
- **Contiguous cursors and replay-to-live handoff ([R10](replicas-guide.md#r10), [R11](replicas-guide.md#r11)):** Advance a client’s acknowledged sequence cursor strictly to the highest contiguous applied edit (holding at `41` if `43` arrives before `42`). On reconnect, subscribe to the live stream *and* buffer incoming events before reading historical replay up to the overlap point, then deduplicate by edit ID before switching to live delivery.
- **Safe compaction resume ([R12](replicas-guide.md#r12)):** When a client’s last sequence falls behind log compaction, serve an authoritative snapshot carrying its exact `snapshot_seq` plus all edits `> snapshot_seq`, ensuring replayed edits already included in the snapshot are idempotent no-ops.

## Prior art

- **Kubernetes Pod Lifecycle (`startupProbe`, `readinessProbe`, `livenessProbe`, `preStop`):** Canonical separation of traffic admission from process restarts and propagation-aware graceful draining within `terminationGracePeriodSeconds`.
- **Authoritative Op-Log + Snapshot Compaction (Google Docs OT / Figma multiplayer sync):** Separating durable sequence-numbered edits from ephemeral socket/presence state with snapshot catch-up behind compacted history.
- **Shapiro, Preguiça, Baquero & Zawirski (SSS 2011):** *"Conflict-Free Replicated Data Types"* — the leaderless/decentralized alternative when edits must converge across disconnected replicas without a single authoritative sequence server.
- **Envoy Proxy Graceful Draining & Outlier Detection:** Coordinating connection draining (`GOAWAY` / `Connection: close`), health-check ejection and gradual traffic shifts without dropping in-flight RPCs.
