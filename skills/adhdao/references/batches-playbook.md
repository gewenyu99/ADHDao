# Mixed batches · Playbook

Constructive design flows for partial-success batch APIs, per-item receipts, interacting-failure isolation and batch sizing backing [Mixed batches](batches.md) and [Mixed batches cases](batches-guide.md).

## Partial-success batch processing

1. **Key every item and receipt by stable item ID, never array position ([B01](batches-guide.md#b01)):**
   - Require a caller-supplied per-item identity inside every batch payload and persist the outcome keyed to `(tenant_id, item_id)` inside the same local transaction as the item’s effect.
   - Return receipts as an ID-indexed map (or explicit `{item_id, status, resource_id, error}` list) so replaying `[C, B]` after `[A, B]` committed returns `B`’s original receipt and executes `C` once without shifting receipts across positions.
2. **Isolate row failures cleanly ([B02](batches-guide.md#b02), [A12](api-contracts-guide.md#a12)):**
   - Decide upfront whether the batch is strictly atomic (all-or-nothing transaction) or partial-success (per-item transaction/savepoint).
   - For partial-success batches, validate and commit each row independently so one malformed item produces a field-level error without rolling back valid neighbors or poisoning subsequent batches, and leave untouched rows distinct from rejected ones.

## Bisection discipline and failure-aware batch sizing

- **Never certify a union from two passing halves ([B03](batches-guide.md#b03), [C27](capacity-guide.md#c27)):** Binary splitting isolates a single poison item quickly, but pairwise interactions (duplicate keys, shared quota exhaustion, cross-row constraints) disappear when items are separated. Always re-run the joined set (or preserve the minimal failing pair) before declaring the batch safe.
- **Size batches under realistic failure rates ([B04](batches-guide.md#b04), [C24](capacity-guide.md#c24)–[C26](capacity-guide.md#c26)):** Larger batches amortize RPC/transaction envelope overhead on healthy runs while magnifying timeout blast radius, memory footprint and replay cost when failures rise. Measure both healthy throughput and repair time per delivered item at the target failure rate and latency deadline before locking in batch size.

## Prior art

- **Andreas Zeller & Ralf Hildebrandt (IEEE TSE 2002):** *"Simplifying and Isolating Failure-Inducing Input"* — formalizes Delta Debugging (`ddmin`) for minimizing failure-inducing subsets while preserving multi-item interacting triggers.
- **Amazon SQS / AWS Lambda `ReportBatchItemFailures`:** Granular partial-batch failure reporting returning exact failed `itemIdentifier`s so succeeded items are deleted instead of reprocessed on retry.
- **Amazon SQS `SendMessageBatch` & Elasticsearch Bulk API:** Per-item request IDs returning independent `Successful`/`Failed` or per-document status receipts, paired with transactional per-item receipt tables so reordered partial-batch retries reconcile cleanly.
