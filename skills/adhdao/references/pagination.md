# Pagination and exports

Open an ID for the case and verification steps.

## Define the snapshot

Use when a reader spans multiple pages, queries or source versions. Skip a single bounded read.

**Trade-off.** Live results show edits immediately. Frozen results require a stable version or materialization.

- [ ] [P01 · Define navigation](pagination-guide.md#p01) — Exercise next, back, deep jumps and saved positions with actual callers. Choose a cursor or offset from required navigation.
- [ ] [P02 · Fix the time boundary](pagination-guide.md#p02) — Resolve a relative time filter once. Add a late record and edit an earlier row. Check membership, order and values separately.
- [ ] [P03 · Freeze the result](pagination-guide.md#p03) — Change a score between pages. Compare the complete result with the ordered snapshot including displayed values.
- [ ] [P04 · Resume exports](pagination-guide.md#p04) — Drop a page reply and restart. Repeat under the same export version. Check identical bytes, revocation, expiry and cleanup.

## Resume exports

Use when a slow reader, multipart transfer or large sort can hold resources. Skip small in-memory replies.

**Trade-off.** Streaming starts sooner. A finished artifact decouples the database from slow clients.

- [ ] [P05 · Limit snapshot lifetime](pagination-guide.md#p05) — Hold a read open with a slow client. Measure occupied connections and retained versions against a materialized copy.
- [ ] [P06 · Measure startup cost](pagination-guide.md#p06) — Run concurrent ordered exports. Measure first-row time, sort spill, memory and temporary disk before blaming transfer.
- [ ] [P07 · Slow the receiver](pagination-guide.md#p07) — Stop the sink and include one huge row. Memory must level off, reads must slow and the deadline must free the connection.
- [ ] [P08 · Restart the final part](pagination-guide.md#p08) — Lose the source near completion and edit it. Resume only with matching source and parts. Hide unfinished output.

## Test cursors

Use when order, filters, visibility or cursor interpretation changes. Skip unordered complete reads.

**Trade-off.** Seeking saves deep scans but cannot freeze moving keys.

- [ ] [P09 · Break ordering ties](pagination-guide.md#p09) — Split a timestamp tie across pages. Match order, direction, precision and null handling. Compare concatenated IDs with one query.
- [ ] [P10 · Delete the anchor](pagination-guide.md#p10) — Delete the final row of page one. Resume using saved sort values and verify the next eligible row survives.
- [ ] [P11 · Move a row](pagination-guide.md#p11) — Move a seen row backward and an unseen row forward. Count repeats and omissions against the promised view.
- [ ] [P12 · Define cursor scope](pagination-guide.md#p12) — Change tenant, sort and filters between pages. Check expiry, malformed tokens, size limits and fresh authorization.

## Measure page cost

Use when deep traversal, totals or diagnostic evidence affects performance. Skip a bounded page without counts or continuation.

**Trade-off.** Maintaining exact rank speeds jumps but moves cost to writes and permissions.

- [ ] [P13 · Benchmark deep pages](pagination-guide.md#p13) — Compare shallow and deep offsets with a seek. Count scanned rows per result after filtering and access checks.
- [ ] [P14 · Price metadata](pagination-guide.md#p14) — Measure totals separately. Test 0, N and N+1 rows. Build the next cursor from row N so the extra row survives.
- [ ] [P15 · Limit diagnostics](pagination-guide.md#p15) — Reconstruct a missing row from traversal ID, safe boundaries and revision. Identify gaps without logging tokens or full pages.

## Follow new commits

Use when a consumer polls for new rows and saves the last ID, sequence, timestamp or its own run time. Skip one-time reads and sources that publish in commit order.

**Trade-off.** Waiting for a settled boundary prevents silent loss. One long transaction can then delay every consumer.

- [ ] [P16 · Commit out of order](pagination-guide.md#p16) — Hold 101 uncommitted, commit 102 and let the consumer save 102. Commit 101. The next poll must still deliver it.
