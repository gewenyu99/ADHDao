# API contracts

Open an ID for the case and verification steps.

## Define responses

Use when a request, acknowledgement, schema or SDK default changes. Skip internal changes with identical calls and effects.

**Trade-off.** A background job shortens the first wait but requires status, ownership and expiry.

- [ ] [A01 · Align operations](api-contracts-guide.md#a01) — Build a second integration from the first. Compare get, list and create for units, timestamps, omissions and errors.
- [ ] [A02 · Test raw HTTP](api-contracts-guide.md#a02) — Use a fixture without the SDK. Omit or repeat fields and change request keys. Verify server-side permission and business limits.
- [ ] [A03 · Test discovery](api-contracts-guide.md#a03) — Give a caller only the published schema. Verify it can find inputs, side effects, versions, status and safe recovery.
- [ ] [A04 · Locate acceptance](api-contracts-guide.md#a04) — Crash after the handler returns. Identify exactly which data, job and owner survive success.
- [ ] [A05 · Match the status](api-contracts-guide.md#a05) — For 201 locate the created resource. For 202 follow pending work to a terminal state without assuming completion.

## Recover writes

Use when clients retry, lose receipts or submit equivalent requests. Skip reads with no new durable effect.

**Trade-off.** A natural key can reuse work but can also suppress a legitimate second request.

- [ ] [A06 · Define request identity](api-contracts-guide.md#a06) — Submit identical inputs deliberately, then retry one after completion. Compare scope, snapshot and intended job count.
- [ ] [A07 · Recover a lost ID](api-contracts-guide.md#a07) — Drop the first reply and clear client state. Recover the job or report ambiguity if several match.
- [ ] [A08 · Commit the receipt](api-contracts-guide.md#a08) — Race the same key and vary one parameter. Fail between effect and receipt. Require one result and an explicit conflict.
- [ ] [A09 · Verify job pickup](api-contracts-guide.md#a09) — Kill the handler after commit before dispatch. A replacement must discover the accepted job without another client request.

## Account for jobs

Use when a worker accepts files, changes state or reports partial results. Skip synchronous all-or-nothing requests.

**Trade-off.** Per-item progress costs storage and makes a precise restart possible.

- [ ] [A10 · Preserve inputs](api-contracts-guide.md#a10) — Restart immediately after acceptance. Verify the worker can retrieve the original bytes and options through the promised window.
- [ ] [A11 · Separate status failures](api-contracts-guide.md#a11) — Fail a status lookup while the job runs. Then fetch a failed job successfully. Neither case should silently resubmit.
- [ ] [A12 · Reconcile every row](api-contracts-guide.md#a12) — Interrupt mid-batch. Reconcile every input ID as created, existing, rejected, pending or uncertain. Untouched rows stay distinct.
- [ ] [A13 · Define terminal states](api-contracts-guide.md#a13) — Exhaust retries. Check the stop reason, affected IDs, committed effects, owner and next safe action.
- [ ] [A14 · Resume selectively](api-contracts-guide.md#a14) — Correct rejected rows only. Reconcile uncertain ones separately and verify earlier successes stay intact.

## Define errors

Use when an error code, message or recovery decision changes. Skip internal log wording.

**Trade-off.** Distinct codes enable automated recovery and create long-lived compatibility obligations.

- [ ] [A15 · Distinguish conflicts](api-contracts-guide.md#a15) — Return two 409s requiring different actions. Check each code gives callers enough information to act safely.
- [ ] [A16 · Preserve error meanings](api-contracts-guide.md#a16) — Compare new codes with retired ones. Reject reuse when either trigger or required action has changed.
- [ ] [A17 · Test unknown errors](api-contracts-guide.md#a17) — Translate an error and send an unknown code. Preserve the raw value and prevent blind retries or false success.

## Preserve compatibility

Use when payloads, decoders, supported versions or published contracts change. Skip a private shape deployed atomically with every reader.

**Trade-off.** Parallel formats protect older consumers but add validation and retirement costs.

- [ ] [A18 · Separate versions](api-contracts-guide.md#a18) — Replay raw payloads through supported SDK and wire-version pairs, including no explicit version. Check meaning before storage.
- [ ] [A19 · Test additive changes](api-contracts-guide.md#a19) — Add a field and an enum value. Test strict decoders, object spread collisions and exhaustive switches. Compare alias values.
- [ ] [A20 · Compare published schemas](api-contracts-guide.md#a20) — Diff against the last published schema. Run unmodified consumers against narrowed types, new requirements and removals.
- [ ] [A21 · Check consumer behavior](api-contracts-guide.md#a21) — Omit a field the consumer needs. Require a failing business assertion even when HTTP and decoding succeed.
- [ ] [A22 · Plan deprecation](api-contracts-guide.md#a22) — Count old clients, retries and delayed events. Confirm migration notice, rollback window and remaining unknown readers before removal.
