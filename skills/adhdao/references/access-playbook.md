# Access and identity · Playbook

Constructive design flows for grant resolution, directory sync, session revocation and tenant-isolated caching/exports backing [Access and identity](access.md) and [Access and identity cases](access-guide.md).

## Grant resolution and directory synchronization

1. **Compute effective access from independent grant sources ([X01](access-guide.md#x01)):**
   - Store direct grants and group-derived grants as separate rows (never overwrite a single boolean flag on the user). Removing a group membership deletes only that group edge so direct grants stay intact while group-only members lose access immediately.
2. **Make full directory syncs fail-closed on truncation and fenced against newer revocations ([X02](access-guide.md#x02), [X03](access-guide.md#x03)):**
   - Stage incoming directory pages against a `sync_run_id` and apply removals **only after proving complete in-scope pagination** (never diff-delete when a page fails or times out mid-scan).
   - Tag every grant/revocation with a monotonic source revision or local revocation epoch so a slow directory scan carrying revision `11` cannot re-grant access that was explicitly revoked at revision `12` ([D14](relational-design-guide.md#d14)).

## Session lifetime, logout and tenant boundaries

- **Fail-closed authentication callbacks ([X05](access-guide.md#x05)):** Validate signature, issuer, audience, nonce/state and expiry strictly on the server before creating any session; treat every identity-library error or missing claim as an explicit denial that leaves session state empty.
- **Explicit logout scope and partial-outage behavior ([X04](access-guide.md#x04), [X06](access-guide.md#x06)):**
  - Define upfront whether sign-out revokes only the current device or every active session (and refresh tokens), and bound the maximum enforcement delay (access-token TTL vs. immediate server-side session/revocation check).
  - Revoke local session state *before* or independently of remote IdP logout calls so an offline identity provider cannot leave local access active, handle local session-store failures explicitly without claiming sign-out succeeded, and report partial outcomes honestly when local sign-out succeeds while remote SSO logout fails.
- **Tenant and viewer isolation across caches and async exports ([X07](access-guide.md#x07), [X08](access-guide.md#x08)):**
  - Include `(tenant_id, role/scope_fingerprint, representation)` — plus `principal_id` whenever direct user grants or object ownership affect visibility — in every authorization-dependent cache key ([X07](access-guide.md#x07)). Measure database buffer-cache hit rates before adding a role cache, and keep security/revocation state out of long-TTL display blobs ([S04](shared-state-guide.md#s04), [D19](relational-design-guide.md#d19)).
  - Re-check caller authorization at export enqueue, during worker generation and on every download request ([X08](access-guide.md#x08)). Note that once a direct object-storage signed URL is minted it bypasses the server gate until expiry, so keep signed-URL TTL strictly within the revocation SLA (or stream downloads through the server gate).

## Prior art

- **Google Zanzibar (USENIX ATC 2019):** Pang et al., *"Zanzibar: Google's Consistent, Global Authorization System"* — relationship-based ACL modeling and `zookie` consistency tokens preventing stale permission evaluations after revocations ("new enemy" problem).
- **OpenID Connect Back-Channel Logout 1.0 (2022):** Server-to-server signed Logout Tokens (`backchannel_logout_uri`) propagating global sign-out across relying parties without depending on browser redirects.
- **RFC 7009 (2013):** *OAuth 2.0 Token Revocation* — standardized token revocation endpoint contract (`POST` with `token` and optional `token_type_hint` at a server-defined revocation URI) bounding credential lifetime on logout or compromise.
- **RFC 7644 (2015):** *System for Cross-domain Identity Management: Protocol* (SCIM 2.0) — enterprise directory provisioning model for paginated user/group synchronization and explicit membership lifecycle updates.
