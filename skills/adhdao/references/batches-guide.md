# Mixed batches · Cases

[Short checks](batches.md) · [Playbook](batches-playbook.md)

- [B01–B02 · Partial results](#b01)
- [B03 · Interacting failures](#b03)
- [B04 · Compare batch sizes](#b04)

## B01

**Reorder a retry.** Saving the last array index makes a reordered retry apply B’s result to C. Totals can still look right.

**Verification.** Key receipts by operation and item. Reorder a subset, repeat an item and send changed data under its old ID. Compare caller IDs with the durable effect ledger. Require an explicit mismatch for conflicting reuse.

## B02

**Isolate a bad row.** A permanently invalid row can be retried forever with its healthy neighbors. Stopping early can mislabel untouched rows as invalid.

**Verification.** Compare the all-valid control with a malformed middle item. Repeat with a transient dependency failure instead. Check which case needs a caller correction, which the service retries and when later work progresses.

## B03

**Rejoin passing halves.** Two changes each register a different handler under the same route. The collision occurs only when both are loaded. Reversing the order may even change the observed winner.

**Verification.** Pin base, order, fixture and environment. Replay the original pair twice, then reverse it. Distinguish order dependence from intermittent failure. Record reruns, blocked time and the unresolved combination if the budget expires.

## B04

**Price a failed batch.** For a batch costing 8 ms plus 100 ms on 5% of batches, expected work is 13 ms per batch before any nested retries. A smaller batch can win even at higher nominal overhead.

**Verification.** Keep volume and resources fixed. Measure actual flush sizes, retries, diagnosis time and delay to healthy rows. Divide total work by successful items. Check sparse traffic separately before raising the limit.
