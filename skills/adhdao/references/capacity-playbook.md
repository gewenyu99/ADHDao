# Capacity planning · Playbook

Constructive modeling flows for SLIs/SLOs, bottleneck normalization, tail latency, queues, connection pools and storage sizing backing [Capacity planning](capacity.md) and [Capacity planning cases](capacity-guide.md).

## Targets, demand math and bottleneck location

1. **Define timely-success objectives per workflow and tenant ([C01](capacity-guide.md#c01)–[C04](capacity-guide.md#c04)):**
   - Separate internal metric (`SLI`), target (`SLO`) and contractual promise (`SLA`), plus distinct loss, delay and staleness bounds for critical writes vs. dashboards.
   - Compute timely success as `(completions within deadline) / (all eligible attempts including errors and timeouts)` so shortening timeouts never fakes improvement ([C02](capacity-guide.md#c02)). Track per-tenant pass rates alongside traffic-weighted averages so large tenants cannot hide a small tenant’s complete outage ([C03](capacity-guide.md#c03)).
   - For asynchronous freshness, clock from authoritative source commit to user visibility and reconcile missing events outside the queue ([C09](capacity-guide.md#c09), [C10](capacity-guide.md#c10)).
2. **Normalize peak demand and find the limiting stage ([C05](capacity-guide.md#c05), [C06](capacity-guide.md#c06), [C11](capacity-guide.md#c11)–[C15](capacity-guide.md#c15)):**
   - Label measured vs. assumed inputs. Call a capacity figure an estimate until a load test at that mix has measured the headroom ([C21](capacity-guide.md#c21)). Sample at short intervals (`1 s` / `10 s`, not just 1-minute averages) matching scale-up latency ([C11](capacity-guide.md#c11)), model back-to-back bursts before backlog clears ([C12](capacity-guide.md#c12)), compare peak percentiles across similar seasons/tenants ([C13](capacity-guide.md#c13)), recover dropped/rejected upstream demand ([C14](capacity-guide.md#c14)), and combine a worker loss with retry amplification ([C15](capacity-guide.md#c15)).
   - Convert every stage (CPU, DB writes, egress bytes, fan-out copies) into **equivalent input events/s**; scaling a non-bottleneck stage can increase downstream contention without lifting throughput ([C06](capacity-guide.md#c06)).
3. **Trace critical-path tail latency and parallel fan-out ([C07](capacity-guide.md#c07), [C08](capacity-guide.md#c08)):**
   - Compare slow traces against matched controls, accounting for overlapping spans to identify the true last required dependency on the critical path ([C07](capacity-guide.md#c07)).
   - For `n` independent required calls each slow with probability `p`, end-to-end slow probability is `1 - (1 - p)^n`. Set distinct deadlines for useful partial results vs. full completion, label missing branches visibly, and verify independence against real traces before adding hedged requests ([C08](capacity-guide.md#c08)).
   - Before fanning out, look for a bulk API. Then check what the client enforces per host, in total and in its queue, and add up every process in the fleet. Give all branches one deadline ([T06](tests-guide.md#t06)) and check that cancelling reaches the other side ([T07](tests-guide.md#t07)).

## Queues, connection pools, batches, storage and limits

- **Transient queue sizing & drain ([C16](capacity-guide.md#c16)–[C19](capacity-guide.md#c19)):**
  - `peak_backlog = existing_depth + max(0, arrival_rate - service_rate) * burst_duration`.
  - `fifo_wait = backlog / service_rate`, while `drain_time = backlog / (service_rate - steady_arrival_rate)` — whenever `service_rate <= steady_arrival_rate` (zero or negative spare drain capacity), the backlog never clears (including saturated-primary logical-replication migrations where `inflow >= replay` fills WAL disk or trips `max_slot_wal_keep_size` — [S29](shared-state-guide.md#s29)). Convert depth to bytes, isolate noisy tenants via per-tenant quotas or separate queues ([C19](capacity-guide.md#c19)), and track oldest-item age end-to-end.
- **Connection pool budgeting (`L = λ × W` — [C20](capacity-guide.md#c20)–[C23](capacity-guide.md#c23)):** Sum real backend connections at maximum deploy overlap (including workers and operator reserve, without double-counting transaction poolers). Estimate steady-state occupancy via Little’s Law (`checkout_rate * mean_hold_time`), split wait vs. SQL vs. external hold time, and isolate heavy exports/rebuilds behind dedicated pool bulkheads so normal traffic stays responsive.
- **Batches, storage tiers, failover, stale reads and log recovery ([C24](capacity-guide.md#c24)–[C39](capacity-guide.md#c39)):**
  - Price batch envelope vs. per-item cost, flush delay and failed-batch rerun overhead ([C24](capacity-guide.md#c24)–[C27](capacity-guide.md#c27)).
  - Size hot/cold storage tiers including replication and indexes, benchmark frequent vs. historical query layouts, verify archive cutoff coverage before hot deletion, and cap historical scan impact ([C28](capacity-guide.md#c28)–[C31](capacity-guide.md#c31)).
  - Document the sustained degraded-throughput trigger and lead time for scaling ([C32](capacity-guide.md#c32)), test instance loss and route failover discovery/reconnection delay ([C33](capacity-guide.md#c33), [C34](capacity-guide.md#c34)), bound replica-lag read guarantees, cold-cache miss amplification and concurrent cache-fill races ([C35](capacity-guide.md#c35)–[C37](capacity-guide.md#c37)), and size stream retention for outage catch-up while testing crashes around effect and checkpoint writes ([C38](capacity-guide.md#c38), [C39](capacity-guide.md#c39)).

## The scaling ladder before horizontal sharding

Never propose read replicas to fix a write bottleneck — every read replica replays 100% of the primary’s write WAL and index updates — and never jump to horizontal sharding before exhausting cheaper rungs that preserve single-database ACID transactions, foreign keys and local joins ([C40](capacity-guide.md#c40), [G08](guarantees-guide.md#g08), [G27](guarantees-guide.md#g27)):

| Rung | Intervention | Bottleneck relieved | Guarantees preserved & trade-off |
| --- | --- | --- | --- |
| 1. Tune & pool | Fix `N+1` queries and composite/covering indexes ([D15](relational-design-guide.md#d15)–[D18](relational-design-guide.md#d18)), add transaction pooling (`PgBouncer` — [C20](capacity-guide.md#c20)–[C23](capacity-guide.md#c23)), cache hot reads ([S03](shared-state-guide.md#s03)–[S21](shared-state-guide.md#s21)) and add read replicas strictly for read QPS | Read CPU/IOPS, connection context-switch overhead, avoidable disk scans | Full ACID, foreign keys and local joins; read replicas introduce bounded lag anomalies ([S06](shared-state-guide.md#s06), [S23](shared-state-guide.md#s23)). |
| 2. Scale vertically | Move the primary to larger single-node hardware (local NVMe, 256 GB–1+ TB RAM, 64–128+ vCPUs) | Single-primary write IOPS, buffer-cache misses and CPU for millions of CRUD users | Full ACID, foreign keys and zero distributed-transaction tax — horizontal sharding is the wrong answer for most companies. |
| 3. Partition functionally | Split independent high-write tables or bounded contexts (`audit_events`, `webhook_deliveries`, telemetry, job queues) onto separate databases | Monolith write WAL contention, vacuum bloat and backup size | Each domain keeps 100% local joins and ACID; cross-domain references move to durable IDs and outbox events ([G15](guarantees-guide.md#g15), [L04](delivery-guide.md#l04)). |
| 4. Shard horizontally | Partition rows of one domain across multiple primaries by tenant/shard key ([S26](shared-state-guide.md#s26)–[S30](shared-state-guide.md#s30)) | Single-domain write ceiling, working-set RAM or single-node backup/restore time beyond Rungs 1–3 | Permanent loss of cross-shard foreign keys, cross-shard ACID without pending-ledger coordination ([S30](shared-state-guide.md#s30)), and single-hop global lookups ([S08](shared-state-guide.md#s08), [S27](shared-state-guide.md#s27)). |

## OLTP row store vs. OLAP column store split

Split transactional mutations from large analytical scans rather than forcing one engine to do both ([C29](capacity-guide.md#c29), [G27](guarantees-guide.md#g27), [S08](shared-state-guide.md#s08)):

| Dimension | OLTP row store (e.g. PostgreSQL) | OLAP column store (e.g. ClickHouse `MergeTree`) |
| --- | --- | --- |
| Best workload | Point lookups, ACID transactions, `UNIQUE` constraints, foreign keys, frequent point updates/deletes | Large append-only analytical scans, aggregations and filtered global views fed via outbox/WAL CDC |
| Storage & scan physics | Row-oriented heap + B-tree indexes | Immutable sorted parts, sparse granule index, column pruning, homogeneous compression and SIMD scans |
| Failure trap | Full-table analytical scans thrash buffer pool and stall OLTP latency | 1-row inserts cause part/merge explosion (batch via Kafka/queue); async mutations are expensive; no OLTP transactions or `UNIQUE` enforcement |

## Prior art

- **Node.js *HTTP*, Go *net/http* and RFC 9113 *HTTP/2*:** Default connection limits in two common clients, and why a cap on connections is not a cap on requests.
- **John D. C. Little (Operations Research 1961):** *"A Proof for the Queuing Formula: L = λW"* — relates steady-state concurrency (`L`), arrival rate (`λ`) and hold/latency time (`W`) for sizing thread pools, DB connections and cache-outage origin load.
- **Jeffrey Dean & Luiz André Barroso (CACM 2013):** *"The Tail at Scale"* — fan-out tail-latency amplification math (`1 - (1 - p)^N`, e.g. `47.4%` at P99 across 64 shards), hedged/tied requests, micro-partitioning and partial-result degradation under stragglers.
- **Daniel Abadi, Peter Boncz, Stavros Harizopoulos, Stratos Idreos & Samuel Madden (Foundations and Trends in Databases 2013) & ClickHouse `MergeTree`:** Column-oriented storage physics (immutable sorted parts, sparse granule indexes, column pruning, compression, vectorized SIMD execution) and why OLAP engines require batched ingest separated from OLTP row stores.
- **Betsy Beyer et al. (O'Reilly 2016):** *Site Reliability Engineering* — canonical SLI/SLO/SLA definitions, error budgets, overload handling and capacity-planning methodology.
- **PgBouncer Transaction Pooling & PostgreSQL Connection Sizing:** Separating high-fan-in application pools from bounded backend PostgreSQL server connections to prevent context-switch and lock-contention collapse.
