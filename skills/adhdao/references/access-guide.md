# Access and identity · Cases

[Short checks](access.md) · [Playbook](access-playbook.md)

- [X01–X03 · Grant changes](#x01)
- [X04–X06 · Session lifetime](#x04)
- [X07–X08 · Tenant boundaries](#x07)
- [X09 · Sensitive output](#x09)

## X01

**Remove one grant.** A user can inherit the same permission twice. A single boolean loses the source of each grant.

**Verification.** Give Pat direct and team access, Jo team access only. Delete the team twice. Compare effective access and surviving grant IDs after both runs. Undo Pat’s direct grant and check denial.

## X02

**Interrupt a directory scan.** A directory lists Ada on page one and Bo on page two. A timeout can look like the end of a shorter list. Keeping an unverified grant forever also violates a revocation deadline.

**Verification.** Repeat with a wrong tenant filter and an expired cursor. Preserve uncertainty until an authoritative lookup or complete in-scope snapshot resolves it. Apply the agreed fallback at the deadline. Verify a real removal on a complete scan.

## X03

**Race sync and revocation.** An older full scan can finish after a newer change. Comparing delivery times makes the last response win even when its data is older.

**Verification.** Replay both versions twice across a restart. Also add a grant at 13. Compare each edge with the authority after catch-up. Check the oldest mismatch age. Without ordered versions, force a fresh lookup before applying a conflicting update.

## X04

**Scope logout.** A fresh sign-in through a still-active provider can look like a local logout failure. A redirect alone proves neither outcome.

**Verification.** Use test identities. Distinguish the old app session, a renewal attempt and a fresh provider callback by opaque test labels. Compare with the promised device scope. Keep credentials out of logs.

## X05

**Validate the callback.** A handler may write a session before the identity library has validated the response. A later error page can hide the write.

**Verification.** Use the configured library’s test fixtures for issuer, audience, expiry, signature and request binding. Check the session store and a subsequent app request for each rejection. Run an accepted fixture as a control.

## X06

**Interrupt logout.** A successful local deletion can coexist with an open provider session. A failed store write can also leave the old local session usable.

**Verification.** Fail the provider and local store separately. Probe the old test session at the deadline. Report only confirmed outcomes. Restore the dependency and verify retry finishes without disturbing a fresh sign-in.

## X07

**Vary the viewer.** A valid membership in two teams still doesn’t grant every operation on every object. A cache keyed only by object ID can erase a correct authorization decision.

**Verification.** Start with a principal, selected tenant, child owner and action. In a test fixture alternate both tenants and two roles, then downgrade one role. Check response fields, cache hits and absence of forbidden writes against uncached reads.

## X08

**Revoke mid-export.** Authorization at submission protects the request. A finished file or long-lived download link can outlive membership.

**Verification.** Define the enforcement point for each stage. Hold sync, revoke a fixture grant and observe existing sessions, worker reads, issued links and fresh downloads. Check denial by the promised deadline and continued access for a permitted colleague.

## X09

**Search the logs.** A handler can mask a field on success and print the whole request when it throws. Traces and third-party error reports often bypass the masking.

**Verification.** Use a unique fake secret in the header, body and URL. Trigger success, validation failure, timeout and an unhandled error. Search every sink for the raw and encoded value. A request ID must still find each failure. Keep that ID in logs or traces and out of metric labels, where each value can create a series ([incident steps](incidents.md)).
