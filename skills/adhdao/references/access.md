# Access and identity

Open an ID for the case and verification steps.

## Grant changes

Use when membership or directory imports decide access. Skip sign-in changes that leave grants alone.

**Trade-off.** Full scans detect dropped events but can replace a newer decision with an older one.

- [ ] [X01 · Remove one grant](access-guide.md#x01) — Remove a group. A direct member keeps access. A group-only member loses it.
- [ ] [X02 · Interrupt a directory scan](access-guide.md#x02) — Drop page two. Nobody on the unread page should lose access merely because the scan ended.
- [ ] [X03 · Race sync and revocation](access-guide.md#x03) — Apply revocation 12, then resume a scan at 11. The revoked grant stays absent.

## Session lifetime

Use when sign-in, renewal or logout changes what a session permits. Skip sign-in copy and styling.

**Trade-off.** Ending one session preserves other devices. A global promise requires evidence from every affected session.

- [ ] [X04 · Scope logout](access-guide.md#x04) — Sign out on device A. Check A, B and renewal separately at the promised cutoff.
- [ ] [X05 · Validate the callback](access-guide.md#x05) — Feed a rejected identity-library result to the callback. It must create no session.
- [ ] [X06 · Interrupt logout](access-guide.md#x06) — Take the provider offline during logout. Check local state and what the UI promises.

## Tenant boundaries

Use when requests, cached results or exports depend on tenant or role. Skip identical public results.

**Trade-off.** Sharing cached output saves work only across callers with the same rights and representation.

- [ ] [X07 · Vary the viewer](access-guide.md#x07) — Warm object 7 for team A. Team B’s object 7 and A’s restricted view must stay distinct.
- [ ] [X08 · Revoke mid-export](access-guide.md#x08) — Revoke access after enqueue, during generation and before download. Test old links at the cutoff.

## Sensitive output

Use when code logs, traces or reports errors about requests, credentials or personal data. Skip output built only from fixed text.

**Trade-off.** Less detail in logs protects people and slows diagnosis.

- [ ] [X09 · Search the logs](access-guide.md#x09) — Send a marked secret through success, rejection and crash paths. The mark must appear in no log, trace or error report.
