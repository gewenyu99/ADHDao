# Product behavior · Cases

[Short checks](product-flows.md) · [Playbook](product-flows-playbook.md)

- [U01–U02 · Mutable links](#u01)
- [U03–U04 · Fan-out](#u03)
- [U05–U06 · Scheduled messages](#u05)
- [U07–U08 · Multipart uploads](#u07)
- [U09–U10 · Live cursors](#u09)

## U01

**Race an alias.** A create path that updates on conflict lets an unrelated caller retarget an existing printed link.

**Verification.** Run simultaneous claims in a fixture. Compare owner, location and both replies. Delete the mapping, attempt reassignment, then follow the old code. Verify the promised tombstone or reuse rule.

## U02

**Disable a cached link.** A deny rule at the origin has no effect on a cached redirect that never reaches it. A late fill can restart the stale window.

**Verification.** Record the actual layer, version and destination for a cold and warm client. Pause an old fill across revocation. Check the maximum served age. Shorten caching or require revalidation if callers otherwise miss the cutoff.

## U03

**Price a large audience.** With 20,000 spare writes/s, reaching 150,000 recipients in five seconds needs 30,000/s even before retries. Average traffic can hide the deficit.

**Verification.** Compare push, pull and a mixed strategy under the same active readership. Include retry traffic and cache reuse. Measure publish-to-visible lag for the large author, a small neighbor and readers following many busy sources.

## U04

**Move a publisher.** Both paths may supply the same item. A stale pushed copy can also survive deletion after the switch.

**Verification.** Keep a single authoritative ordered fixture. Race cutover with edits, removal and permission changes. Compare IDs, versions and visibility before and after a page boundary. Verify rollback does not restore withdrawn posts.

## U05

**Withdraw permission.** A scheduler can authorize a notification hours before dispatch. A late opt-out may occur after the last cancellable point.

**Verification.** Define that point. Join event, recipient, channel, preference revision, decision time and receipt. Reconcile a lost reply before replay. Verify a suppressed send has no provider effect and a permitted one has one.

## U06

**Cross a clock change.** A date plus local hour may occur twice or never. A fixed UTC interval can drift from the user’s chosen wall time.

**Verification.** Use a clock fixture with a gap and a fold. Set skip, shift or repeat rules explicitly. Move time zones while queued, restart across the boundary and verify the next legitimate occurrence still fires.

## U07

**Resume a changed source.** Equal byte length does not establish source identity. A worker can match the upload ID while reading a replaced local file.

**Verification.** Pin source version, ranges, receipts and base revision. Verify the finished object with a supported whole-file integrity check. Price part count, setup, completion, memory at peak concurrency and one retried part.

## U08

**Lose the finish reply.** Finding the finished object proves storage succeeded. The version pointer may still refer to a different edit.

**Verification.** Restart with the original base. Check object completion and conditional publication separately. Expose one complete manifest. Keep conflicting objects reachable until resolved. Collect only abandoned parts and objects unreachable from retained history.

## U09

**Resume across hidden items.** A naive client can wait forever for a protected event. Advancing on every gap loses ordinary edits.

**Verification.** Use authorized server checkpoints or opaque gap markers. Verify progress without exposing hidden content. Repeat with a deleted item and a real omission. Require replay for the missing visible edit.

## U10

**Crash before saving position.** A cursor saved ahead of local application skips work. Saving it later requires a safe replay. One device’s progress may also mask another’s gap.

**Verification.** Kill at each durable boundary. Reconnect both devices against overlapping live and historical data. Compare the resulting views with authorized history. Apply each edit once and resume from the last contiguous position on each device.
