# Pagination and exports · Playbook

Constructive design flows for cursor pagination, commit-order polling and streaming exports backing [Pagination and exports](pagination.md) and [Pagination and exports cases](pagination-guide.md).

## Choosing a traversal and snapshot strategy

1. **Let navigation and consistency needs choose the mechanism ([P01](pagination-guide.md#p01)–[P03](pagination-guide.md#p03)):**

| Need | Pattern | Trade-off |
| --- | --- | --- |
| Sequential feeds, deep browsing | Keyset seek (e.g. `WHERE (sort_key, id) < ($1, $2)` for non-null same-direction keys) | Constant-cost index seek ([P13](pagination-guide.md#p13)); live sort-key edits can move rows across boundaries ([P11](pagination-guide.md#p11)). |
| Small bounded admin tables with random page jumps | Offset (`LIMIT n OFFSET k`) | Simple random jumps; degrades linearly with depth, shifts on inserts/deletes ([P11](pagination-guide.md#p11), [P13](pagination-guide.md#p13)), and explodes to `O(N × (offset + limit))` across `N` shards. |
| Audited reports, ranked snapshots, large exports, or cross-shard global views | Materialized snapshot / durable export file / CDC read model | Freezes membership, order and displayed values ([P03](pagination-guide.md#p03), [P05](pagination-guide.md#p05)), or projects cross-shard global views via outbox/WAL CDC to avoid `N`-shard scatter-gather P99 amplification (`1 - (1 - p)^N`, [S08](shared-state-guide.md#s08), [C08](capacity-guide.md#c08)); pays upfront build and bounded staleness. |

2. **Build sound keyset cursors:**
   - **Total deterministic order:** Append a unique immutable tie-breaker (`id`) and match continuation predicates, directions, timestamp precision and `NULL` policy identically to `ORDER BY` ([P09](pagination-guide.md#p09)). Note that tuple comparisons `(sort_key, id) < ($1, $2)` break on nullable `sort_key` (`UNKNOWN` drops remaining `NULL` rows) and on mixed sort directions (`ORDER BY sort_key DESC, id ASC` requires `(sort_key < $1) OR (sort_key = $1 AND id > $2)`).
   - **Value-based anchors & `LIMIT N + 1`:** Store the boundary’s sort values inside the cursor — never look up the last row by ID, which breaks if it is deleted ([P10](pagination-guide.md#p10)). Fetch `N + 1` rows to compute `has_more`, drop row `N + 1`, and encode the cursor from row `N` ([P14](pagination-guide.md#p14)). Price exact total counts separately from row fetches.
   - **Opaque scoped cursors:** Bind opaque server tokens to tenant, sort, filter fingerprint and expiry; re-enforce authorization on every page and reject tampered or oversized tokens before querying ([P12](pagination-guide.md#p12)). Log only safe traversal IDs and redacted boundaries ([P15](pagination-guide.md#p15)).

## Commit-order polling and streaming exports

- **Polling without missing out-of-order commits ([P16](pagination-guide.md#p16)):** Never resume a consumer strictly by auto-increment ID, transaction start time or poll clock — an earlier open transaction can commit after a higher ID was already saved. Pick one safe visibility boundary:
  1. **PostgreSQL `xid8` + `pg_snapshot_xmin(pg_current_snapshot())`:** Store writing transaction ID (`pg_current_xact_id()`), read rows and `xmin` in the **same SQL statement** (or one `REPEATABLE READ` transaction), stop strictly below `xmin`, and resume ordered by `(txid, id)`. Note that any unrelated long-running write transaction pins `xmin` cluster-wide until it finishes.
  2. **Per-feed serialized counter:** Update one counter row per tenant/feed inside the event insert transaction when feed write throughput allows serialization.
  3. **Logical WAL / CDC stream:** Consume changes strictly in database commit order.
- **Versioned client resume & bounded-memory streaming exports ([P04](pagination-guide.md#p04)–[P08](pagination-guide.md#p08)):**
  - Pin relative time filters once ([P02](pagination-guide.md#p02)). Bind client page tokens to the export version so re-fetching after a dropped reply returns identical bytes within the retention window while re-checking ongoing access and making consumer processing idempotent ([P04](pagination-guide.md#p04)).
  - Avoid holding database snapshots across human think time — stream from a bounded worker (`COPY` or cursor batching) with an index matching `ORDER BY` so concurrent blocking sorts cannot exhaust temp disk ([P05](pagination-guide.md#p05), [P06](pagination-guide.md#p06)). Enforce bounded buffers and backpressure from DB driver to uploader ([P07](pagination-guide.md#p07)), verify checksums and source snapshot identity on multipart resume, and publish the manifest only after all parts validate ([P08](pagination-guide.md#p08)).

## Prior art

- **Markus Winand:** *Use The Index, Luke* / *SQL Performance Explained* — foundational analysis of keyset ("seek method") pagination vs. `OFFSET` scan cost and B-tree index order matching.
- **Relay GraphQL Cursor Connections Specification:** Standard opaque cursor wire contract (`edges`, `pageInfo`, `endCursor`, `hasNextPage`, commonly implemented via an `N + 1` fetch) decoupling client navigation from storage indexes.
- **PostgreSQL 13+ `pg_snapshot_xmin(pg_current_snapshot())` & `xid8`:** Built-in 64-bit transaction-ID visibility watermark preventing out-of-order commit skips during table polling.
- **PostgreSQL `COPY ... TO STDOUT` & AWS S3 Multipart Upload:** Streaming export pipeline bounding worker memory via backpressure and publishing finalized multi-part objects atomically via manifest completion.
