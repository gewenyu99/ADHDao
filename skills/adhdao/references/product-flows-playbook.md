# Product behavior · Playbook

Constructive design flows for mutable redirects, audience fan-out, scheduled notifications, resumable uploads and live client cursors backing [Product behavior](product-flows.md) and [Product behavior cases](product-flows-guide.md).

## Links, fan-out and scheduled delivery

1. **Mutable short links and revocable redirects ([U01](product-flows-guide.md#u01), [U02](product-flows-guide.md#u02)):**
   - Enforce alias uniqueness in the database (`UNIQUE (alias)`) so two concurrent creators racing on the same code produce one owner and one clear conflict without letting the loser overwrite the destination ([G10](guarantees-guide.md#g10)).
   - Never serve mutable or revocable links with `301 Moved Permanently`, `308 Permanent Redirect`, or long immutable `Cache-Control` headers — browsers heuristically cache permanent redirects and bypass takedowns. Use `302`/`307` with explicit short `max-age` / revalidation budgets matched to the takedown SLA.
2. **Push vs. pull vs. hybrid fan-out ([U03](product-flows-guide.md#u03), [U04](product-flows-guide.md#u04)):**
   - Price push write load upfront (`publish_rate * follower_count` vs. spare write capacity and visibility deadline). Use push for normal-audience authors, pull-merge at read time for high-fan-out ("celebrity") authors, and version the publisher’s delivery mode so switching push <-> pull mid-post never duplicates or drops items for active readers.
3. **Consent-checked, DST-safe scheduled messages ([U05](product-flows-guide.md#u05), [U06](product-flows-guide.md#u06)):**
   - Store recurring user schedules as wall-clock local time + IANA zone ID (`<IANA zone>`) rather than a fixed UTC offset, with an explicit policy for spring-forward missing times (shift forward vs. skip) and fall-back repeated times (send once on first occurrence). When materializing `next_run_at_utc` in advance, recompute pending UTC fire times whenever IANA `tzdb` updates alter DST rules.
   - Re-check user opt-out/consent state immediately before provider dispatch, and record honestly that consent withdrawn *after* provider acceptance cannot retract an already-accepted send.

## Resumable uploads and live filtered cursors

- **Version-checked multipart uploads ([U07](product-flows-guide.md#u07), [U08](product-flows-guide.md#u08)):** Bind every multipart session to an immutable source checksum/etag and part hashes so resuming after a local file edit cannot splice two source versions together ([P08](pagination-guide.md#p08)). Publish the finalized object using a conditional revision guard (`If-Match` / `expected_revision`) so a retried completion after a dropped reply cannot overwrite a newer committed edit.
- **Filtered live cursors and crash-safe checkpoints ([U09](product-flows-guide.md#u09), [U10](product-flows-guide.md#u10)):** When authorization filters hide events from a client’s stream, advance the server-signed cursor past filtered positions cleanly while preserving gap detection for truly missing *visible* events. Persist client edits durably before advancing the local resume checkpoint, and reconcile replay on restart across both the same device and a second device.

## Prior art

- **RFC 9110 (2022):** *HTTP Semantics* — cacheability rules distinguishing `301`/`308` permanent redirects from `302`/`307` temporary redirects and conditional `If-Match` preconditions for safe resource publication.
- **Twitter Timelines Hybrid Fan-Out Architecture (Raffi Krikorian, QCon SF 2012 / InfoQ 2013):** Combining fan-out-on-write for typical accounts with fan-out-on-read merging for high-follower accounts to bound write amplification and delivery latency.
- **IANA Time Zone Database (`tzdb`):** Canonical zone identifiers and historical/future DST transition rules required for unambiguous wall-clock scheduling.
- **tus Resumable Upload Protocol & AWS S3 Multipart Upload:** Chunked offset/part-checksum verification with explicit finalize/abort lifecycle preventing mixed-version or half-written objects.
