# API contracts · Cases

[Short checks](api-contracts.md) · [Playbook](api-contracts-playbook.md)

- [A01–A05 · Define responses](#a01)
- [A06–A09 · Recover writes](#a06)
- [A10–A14 · Account for jobs](#a10)
- [A15–A17 · Define errors](#a15)
- [A18–A22 · Preserve compatibility](#a18)

## A01

**Align operations.** A developer familiar with getUser may infer that listUsers returns a collection and uses the same timestamps. If one endpoint changes seconds to milliseconds, completely valid values can still corrupt ordering. Reuse a real consumer's parsing code across sibling endpoints.

**Verification.** Check that get and list methods, resource names, timestamp formats and units, optional fields, response envelopes and errors have consistent meanings. Try writing a second integration using the conventions of the first.

## A02

**Test raw HTTP.** An SDK can help a caller generate an idempotency key or choose a valid enum. A script or agent can bypass those conveniences. Unique request IDs provide no defense against unauthorized requests or repeated distinct business actions.

**Verification.** Bypass the SDK. Check which invariants survive missing, forged or repeated inputs. Enforce permissions and business limits on the server even when a client generates a fresh key every time.

## A03

**Test discovery.** A caller may have only a tool description and no SDK. If createExport returns a job reference without explaining how to monitor it, an agent may call create again. Give the caller the operation contract and see whether it can recover from a timeout without guessing.

**Verification.** Give a caller or agent only the published entry point, schema or tool description. Can it discover required inputs, side effects, version, status lookup and recovery instructions? Compare the examples with real responses.

## A04

**Locate acceptance.** Awaiting a job record is usually short. Awaiting generation of a large CSV holds the HTTP request for the job's lifetime. Give each function a precise return type and inspect what is durable when the promise resolves, including on instant worker failure.

**Verification.** Identify the client, handler, service, store and worker. Establish what each awaited call returns, when writes commit and who owns execution. Stall the worker and observe whether submission still returns the promised durable record. Treat missing implementation details as unknown.

## A05

**Match the status.** A POST that creates a durable import resource can return 201 even when its processing state is queued. A 202 communicates that processing was accepted and may fail later. Either contract can give the caller a status URL. Monitoring obligations come from the workflow.

**Verification.** For 201, identify the newly created resource and its URI. A queued job can exist before its output does. For 202, describe the pending work and how to monitor it. Verify callers can distinguish submission, status lookup and final outcome, including failure.

## A06

**Define request identity.** Two exports ending at midnight can differ when late records arrive, permissions change or customers request different formats. Only reuse a result under the same scope and source version. Repeating the same filters can also be a legitimate request for a new snapshot.

**Verification.** Try two intentional submissions with identical inputs and a delayed retry after completion. If the domain equates them, enforce the natural key atomically. Check tenant, permissions, filters, snapshot and late arrivals before reusing output. Sharing a file need not merge independent jobs.

## A07

**Recover a lost ID.** A client can lose the only copy of a server-generated ID after the server commits. A natural unique lookup can recover an unambiguous job. Otherwise a preexisting operation key connects later retries to the original work. An ambiguous list of recent jobs cannot prove identity.

**Verification.** Drop the response before the client learns the job ID. Try an authorized lookup after losing local state. If multiple jobs match, expose the ambiguity. If retry needs a client key, create it before sending, preserve it across attempts and document its scope, expiry and payload mismatch behavior.

If recovery requires a caller key, persist it before the first send. Document who can reuse it, until when and what a parameter mismatch returns.

## A08

**Commit the receipt.** Saving a key and a job in separate commits can leave either a key pointing nowhere or a second submission free to create another job. A pending job already has an identity. Returning that identity lets the caller poll without tying up a handler.

**Verification.** Race two submissions. Stop after creating the job but before saving a separate deduplication record. Verify a single constrained insert or shared transaction prevents duplicates. Check the losing caller can retrieve the correct job in any lifecycle state.

## A09

**Verify job pickup.** A worker that relies exclusively on an in-memory notification can miss work even when the database shows accepted. A durable poller or outbox bridges process death. Keep the original submission offline during the test so caller retries cannot hide the gap.

**Verification.** Kill the process after commit and before dispatch, then remove the caller. Show how a worker discovers the job from durable state, such as a jobs table or transactional outbox. Measure time to recovery. A catch block cannot run after process death.

## A10

**Preserve inputs.** A queued CSV import may depend on a temporary upload or a link that expires during a long outage. A new worker must be able to recover the same bytes, mapping rules and source revision, subject to the declared deletion policy.

**Verification.** Restart the host immediately after acknowledgement. Verify a replacement can retrieve the exact source data and processing options for the promised recovery window, even when the client never returns.

## A11

**Separate status failures.** A status resource can truthfully return HTTP 200 with a failed import and reasons. A temporary failure of that GET leaves the import outcome unknown. Retrying submission in response to failed polling can duplicate an otherwise healthy job.

**Verification.** Retrieve a failed job through its authorized status URL. Then make the lookup unavailable while a job is running. Verify callers distinguish a successful read of a failure from an unavailable status and avoid resubmitting on a polling error.

Walk a valid client through job success, failure, expiry and a failed status read. Check each response against the allowed transitions. A lookup failure must not trigger another submission.

## A12

**Reconcile every row.** For 100,000 inputs, 60,000 successes and 500 rejected rows leave 39,500 unexplained. Reconcile row identities as well as totals because a duplicate can hide an omission. Give invalid rows a reason, existing rows an explicit outcome and pending work an owner.

**Verification.** Interrupt a batch midway. Reconcile stable row identities and counts against the input, including existing records, rejected rows, pending work and uncertain writes. For a full-coverage contract, allow partial success only when each row has a definitive outcome. Never relabel untouched rows as invalid.

## A13

**Define terminal states.** A database outage can leave valid rows untouched. A terminal failure may be warranted after the recovery budget is exhausted if the status describes those rows and the reason processing stopped. Silent omissions violate a promised complete pass.

**Verification.** Exhaust automatic retries. Check who takes over, when they escalate and what permits a final stop. If processing must end early, report the reason, affected rows, committed effects and next safe action. A bare “unprocessed” count cannot explain a terminal decision.

## A14

**Resume selectively.** A malformed email needs a corrected input. A timeout during a committed insert needs a lookup against a durable row identity. Sending both categories back to the customer for re-upload invites duplicate side effects and loses the distinction.

**Verification.** Give the caller actionable reasons for rejected rows and a way to submit corrections. Resume interrupted work from durable evidence, reconcile uncertain effects first and prove prior successes remain intact. Keep responsibility with the service for recoverable infrastructure faults.

## A15

**Distinguish conflicts.** A duplicate job and mismatched parameters under a reused key can both be conflicts. Opening a prior job works for one and is wrong for the other. A machine-readable branch plus an authorized resource reference lets a caller select the appropriate action.

**Verification.** Map each distinct recovery decision to a stable machine-readable code. For example, two 409 responses might require opening an existing job or correcting a key mismatch. Check that each response offers a safe next action and appropriate context, such as a permitted resource link, field, documentation or request ID.

## A16

**Preserve error meanings.** An old client may still switch on a retired enum value. Reusing it for a new error can cause a blind retry years later. Preserve the definition and recovery semantics in a registry that the contract tests consult.

**Verification.** Compare the proposed code, triggering condition and safe handling with a registry that retains retired codes. Reserve each identifier permanently. Reject reuse or semantic drift, even across versions. Introduce a fresh code and a migration plan when the required response changes.

## A17

**Test unknown errors.** A free-form message can change wording or language at any release. A handler parsing it can silently stop recognizing recoverable cases. A future error code should propagate useful context and a conservative fallback rather than disappearing inside an exhaustive switch.

**Verification.** Change or localize the human message and verify raw clients and SDK handlers still choose the same action by code. Send an unknown code to an older client. Preserve the raw value for diagnostics and verify a safe fallback without blind replay or false success.

## A18

**Separate versions.** Upgrading the official client cannot repair installations pinned to an earlier SDK or raw HTTP consumers. Give a client with no version header a defined contract. Test both an old SDK and a minimal direct request during the migration.

**Verification.** List supported pairings and the default for unversioned callers. Exercise direct HTTP and old clients against their promised contracts. Require an explicit transition for breaking changes, including field renames.

Check raw, decoded and normalized forms of a missing field, actual zero and a timestamp with a nonzero offset. Compute expected values independently. Replay a delayed event from the oldest supported producer.

## A19

**Test additive changes.** A strict decoder can reject a new optional key. A spread into application state can overwrite a local status. If state and status coexist, a conflicting pair can produce different behavior across versions even when both names deserialize successfully.

**Verification.** Check strict decoders, object spreads that overwrite local fields, and exhaustive switches. Decide whether enums permit future values. For open enums, verify older clients preserve unknown values safely. If temporarily returning two aliases, derive both from the same source and test agreement.

When the decoder cannot preserve an unknown shape, verify the record is rejected or quarantined before irreversible acknowledgement or aggregation. Compare both aliases against one source.

## A20

**Compare published schemas.** Producer tests often evolve with the change and can all stay green while an existing integration fails. Use a published baseline outside the current change. A schema diff catches shape changes while a historical client exercises runtime interpretation.

**Verification.** Diff schemas in CI for removals, type or requiredness changes and narrowed values. Flag changes for review. Run relevant consumer-provided contracts and unmodified supported SDKs. Check compatibility using the external promise even when all current producer tests pass.

## A21

**Check consumer behavior.** A client may silently interpret a missing active flag as false. A 200 response and successful decoding can therefore hide a complete provisioning outage. Assert the created directory entry or the customer's intended decision.

**Verification.** For a changed field, exercise one real consumer decision. For example, omit a field used to provision an active user and prove the test catches skipped provisioning even when HTTP and deserialization succeed.

## A22

**Plan deprecation.** A request log can establish that a client reached an old route. It rarely reveals whether the client read a particular response property. Combine version usage, notices, migration feedback and a rollback window. Low observed traffic alone may hide a monthly critical job.

**Verification.** Provide notice channels reachable by existing HTTP clients and SDKs, a migration path, support window and sunset criteria. Track requested API versions and known SDK cohorts. Request logs alone cannot establish which response fields a caller reads. Record unknown consumers and a rollback plan before removal.

Check producer retirement separately from consumer traffic. Drain queued retries and in-flight historical events, then test fallback decoding before removing old support.
