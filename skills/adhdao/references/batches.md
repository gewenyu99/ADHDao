# Mixed batches

Open an ID for the case and verification steps.

## Partial results

Use when items can commit independently, reorder or resume. Skip atomic groups with an unambiguous result.

**Trade-off.** Per-item receipts cost writes. Replaying a whole batch is safe only if repeated effects are harmless.

- [ ] [B01 · Reorder a retry](batches-guide.md#b01) — Commit A and B, lose the reply, then send C and B. B keeps its receipt and C runs once.
- [ ] [B02 · Isolate a bad row](batches-guide.md#b02) — Send valid, invalid, valid. Check both valid IDs, the rejected field and the next batch.

## Interacting failures

Use when the system splits failed groups to identify a culprit. Skip independently decided items without shared state.

**Trade-off.** Bisection saves runs for a single cause. Interactions require preserving the exact failing combination.

- [ ] [B03 · Rejoin passing halves](batches-guide.md#b03) — Run A and B separately, then together. Two green halves cannot certify their union.

## Compare batch sizes

Use when batching trades setup costs against retries and time to completion. Skip fixed-size requests without a recovery cost.

**Trade-off.** Failure frequency can reverse the best healthy-run size.

- [ ] [B04 · Price a failed batch](batches-guide.md#b04) — Compare saved requests with repair time per delivered item at the same latency limit.
