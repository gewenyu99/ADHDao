# API contracts · Playbook

Constructive design flows for HTTP semantics, idempotent writes, async jobs, typed errors and backwards-compatible evolution backing [API contracts](api-contracts.md) and [API contracts cases](api-contracts-guide.md).

## Sync vs. async contract and idempotent writes

1. **Make durability, discovery and status semantics explicit on every mutating endpoint:**
   - Align resource naming, timestamp units, optionality and envelopes across sibling `get`/`list`/`create` operations, validate all invariants against raw HTTP without SDK conveniences, and make required inputs, side effects, status lookup and timeout recovery discoverable from the published schema or tool description alone ([A01](api-contracts-guide.md#a01)–[A03](api-contracts-guide.md#a03)).
   - Return `201 Created` (with resource URI) whenever a durable resource is created — including a durable queued job resource — or `202 Accepted` to signal accepted async processing that may fail later; in either async case provide a status URL and terminal-state contract without implying completion ([A04](api-contracts-guide.md#a04), [A05](api-contracts-guide.md#a05)).
2. **Design idempotency around atomic receipt commit ([A06](api-contracts-guide.md#a06)–[A08](api-contracts-guide.md#a08)):**
   - Require clients to generate and persist an `Idempotency-Key` before the first send (or expose an unambiguous natural-key lookup when the domain equates identical inputs).
   - Enforce receipt uniqueness strictly on `(tenant_id, actor_id, endpoint, idempotency_key)` and store `normalized_request_hash` as a **non-key column** committed in the **same transaction** as the domain write or job creation — never put the parameter hash in the unique key, or a mismatched replay will silently create a duplicate instead of colliding.
   - On key collision: compare `normalized_request_hash`, return the stored outcome for matching parameters (within documented key TTL), and return a distinct machine-readable conflict error (`409` or `422`) when parameters differ ([A15](api-contracts-guide.md#a15)).
3. **Guarantee durable async pickup and complete job accounting ([A09](api-contracts-guide.md#a09)–[A14](api-contracts-guide.md#a14)):**
   - Discover queued jobs from durable state (jobs table or outbox), never an in-memory notification alone ([A09](api-contracts-guide.md#a09)). Persist immutable input bytes/options for the full promised recovery window ([A10](api-contracts-guide.md#a10)).
   - Separate status-endpoint transport failures (`5xx`/timeout on `GET /jobs/:id`) from a `200 OK` response carrying `status: "failed"` so clients never resubmit a healthy job on polling errors ([A11](api-contracts-guide.md#a11)).
   - For multi-row jobs, classify every input ID explicitly (`created`, `existing`, `rejected`, `pending`, `uncertain`) with terminal stop reasons so callers can resume selectively without relabeling untouched rows ([A12](api-contracts-guide.md#a12)–[A14](api-contracts-guide.md#a14)).

## Typed errors and safe contract evolution

- **Stable machine-readable errors:** Use structured error payloads with stable, single-meaning codes (never recycle a retired code for a different trigger or client action — [A15](api-contracts-guide.md#a15), [A16](api-contracts-guide.md#a16)). Ensure clients treat unknown codes conservatively (no blind retry or false success — [A17](api-contracts-guide.md#a17)).
- **Versioned, additive-safe evolution:** Keep wire version explicit and test raw payloads across supported versions ([A18](api-contracts-guide.md#a18)). Treat new enum variants and fields as potential breaks for strict decoders and exhaustive switches ([A19](api-contracts-guide.md#a19)). Diff published schemas in CI, run consumer business-behavior assertions, and measure live legacy traffic before retiring old contracts ([A20](api-contracts-guide.md#a20)–[A22](api-contracts-guide.md#a22)).

## Prior art

- **RFC 9110 (2022):** *HTTP Semantics* — authoritative definitions for `201 Created`, `202 Accepted`, `204 No Content`, `409 Conflict`, safe/idempotent method semantics and status-code obligations.
- **RFC 9457 (2023):** *Problem Details for HTTP APIs* (obsoleting RFC 7807) — standard machine-readable error envelope (`type`, `title`, `status`, `detail`, `instance` plus extension fields) for typed conflict and recovery branches.
- **Brandur Leach (Stripe, 2017):** *"Designing Robust and Predictable APIs with Idempotency"* & *"Implementing Stripe-like Idempotency Keys in Postgres"* — atomic idempotency-key uniqueness, parameter-mismatch rejection, Postgres recovery points and safe retry contracts.
- **OpenAPI / Buf Schema Breaking-Change Linters:** Automated schema diffing against the last published contract to catch narrowed types, required-field additions and removed enum values before release.
