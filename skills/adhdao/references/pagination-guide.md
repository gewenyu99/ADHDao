# Pagination and exports · Cases

[Short checks](pagination.md) · [Playbook](pagination-playbook.md)

- [P01–P04 · Define the snapshot](#p01)
- [P05–P08 · Resume exports](#p05)
- [P09–P12 · Test cursors](#p09)
- [P13–P15 · Measure page cost](#p13)
- [P16 · Follow new commits](#p16)

## P01

**Define navigation.** A feed that needs only the next slice can seek from its last visible key. A reviewer citing page 237 expects stable positions and often a total count. A fixed result can buy those properties at the price of construction and retention.

**Verification.** Identify who needs sequential scrolling, backtracking, random page jumps, bookmarks or an exact total. Compare offsets for small stable lists, keysets for sequential traversal and materialized positions for a fixed result. Exercise the actual navigation path.

## P02

**Fix the time boundary.** A last-hour filter computed anew on each page advances the window while the user reads. Pinning the cutoff fixes that boundary, but a record inserted later with an older timestamp can still enter. Specify whether the contract includes such arrivals.

**Verification.** Distinguish a live feed from an export at a specified instant. Define membership, sort keys and displayed values independently. Resolve relative time filters once for a fixed traversal. Test late arrivals and edits inside the time window since pinning the clock alone cannot freeze data.

## P03

**Freeze the result.** A transaction scored 87.5 can jump to 99.9 behind the reader's previous cursor. Saving only ordered IDs freezes the sequence while joining current scores can display an apparently unsorted page. Save the promised displayed values or immutable source versions too.

**Verification.** Use one consistent source version or materialize from a consistent read. Keep the required fields or immutable version references. Joining frozen IDs to live scores can corrupt the output. Change rows during the build and compare every page with the original ordered result.

## P04

**Resume exports.** A client can finish processing a page and lose its checkpoint. Returning that page again is correct for a stable export yet can apply its effects twice. Scope tokens to the export, confirm ongoing access, and make consumer processing replayable.

**Verification.** Bind page positions to the export version. Check restart, access control, retention, expiry and cleanup across connections. Drop a response and verify a repeat fetch returns the same page within the retention window. Check consumer deduplication or atomic checkpointing separately if processing must occur once.

## P05

**Limit snapshot lifetime.** Holding a snapshot across human think time can pin a connection and old row versions. A bounded worker can stream one consistent result to durable storage and release the database before readers paginate. Decide whether the snapshot represents enqueue time or execution time.

**Verification.** Identify the snapshot instant promised to the customer and when the database actually takes it. Compare a single statement, multiple reads in one repeatable snapshot and a durable result. A file can be the materialized result. Measure connection occupancy and retained row versions if a slow client controls transaction duration.

## P06

**Measure startup cost.** Streaming COPY output can bound transfer memory while the source query must still sort millions of rows. A slow first byte may come from a blocking sort. Several concurrent sorts can exhaust temporary space despite small upload buffers.

**Verification.** Inspect the query plan for a large ordered export. Measure time to first row, peak memory and temporary disk under concurrent runs. A streaming driver can still sit behind a full sort that spills to disk.

## P07

**Slow the receiver.** A producer reading 80 MB/s with an uploader accepting 20 MB/s accumulates 60 MB/s until a buffer limit forces backpressure. Unbounded in-flight parts defeat a small stream buffer. Observe total process memory and cancellation at the database.

**Verification.** Slow or stall the upload and observe reads from the database. Bound buffers throughout the driver, worker and uploader, including in-flight parts and large rows. Verify memory levels off, reads slow, and a stall deadline releases the connection.

## P08

**Restart the final part.** Retrying the final part from a later snapshot can combine two individually valid files into a result that never existed. Keep object identity, checksums and snapshot identity together. Publish a manifest only after all parts are validated.

**Verification.** Lose the source connection late in a multipart upload, then change the source. Resume only with proof that the source version and saved parts still match. Otherwise restart under the agreed snapshot policy or report failure. Verify cleanup of abandoned parts and that readers can access only a finalized result.

## P09

**Break ordering ties.** If ten records share a timestamp at a page boundary, a timestamp-only comparison can skip the remaining ties. For descending time and ID use a strict comparison on the pair. Mixed order directions require matching comparisons for each component.

**Verification.** Append a unique stable tiebreaker when keys repeat. Match the continuation predicate to the full ordering, directions, precision and null policy. Place a tie across a page boundary and compare concatenated IDs with a single ordered query.

## P10

**Delete the anchor.** A saved boundary of ID 8 remains meaningful with descending IDs even if row 8 vanishes. A predicate of id < 8 can continue immediately. Looking up the missing anchor creates an avoidable failure in an otherwise valid traversal.

**Verification.** Delete the last returned row between requests. Verify the next page still seeks past the saved ordering values or follows an explicit recovery contract. Avoid requiring a lookup of the vanished row to reconstruct its sort key.

## P11

**Move a row.** After reading 9 and 8, deleting 9 moves 7 into the first two positions, so offset two skips it. Keysets handle that shift. A live change to the sort key can still cross a keyset boundary in either direction.

**Verification.** Insert or delete before an offset. In a separate test move an unseen row ahead of a saved keyset boundary and a seen row behind it. Check for omissions and repeats. A unique tiebreaker settles ties within one read but cannot freeze ranks across reads.

## P12

**Define cursor scope.** Publishing an internal tuple format can bind future index and ordering changes to every integration. Expose a meaningful anchor when clients need to construct positions. For server-owned tokens enforce scope, size, expiry, sort and filter compatibility before doing expensive work.

**Verification.** Expose a public position only when clients need a stable domain key. For opaque tokens document how to continue, stop and recover after expiry. Test changed filters, scope, order, oversized inputs and invalid tokens. Recheck permissions and server limits regardless of encoding.

## P13

**Benchmark deep pages.** A B-tree can seek a key without knowing how many visible qualifying records precede it. Deep offsets can scan a long prefix even in index order. Subtree counts help only if maintained for the actual filtered, visible ordering at acceptable write cost.

**Verification.** Compare rows scanned and returned for early and deep offsets versus a seek with a matching index and realistic filters. An ordered scan can avoid sorting while still walking skipped rows. Challenge assumptions that dense IDs or subtree counts equal visible rank after gaps, filtering or permission checks. Price writes and contention for maintained ranks.

## P14

**Price metadata.** Returning 50 rows may be cheap while counting millions of filtered matches dominates latency. A cached total can lag changes. Fetching 51 rows answers whether another page exists, but the cursor must resume after the fiftieth to avoid dropping the extra record.

**Verification.** Measure counts, facets and permission summaries separately from row retrieval. Specify precision, freshness and acceptable inconsistencies. If only continuation matters, fetch one extra qualifying row and build the cursor from the last row delivered. Check empty, exact-size and overfull final batches.

## P15

**Limit diagnostics.** An omitted row may reflect query instability, concurrent updates or a stale continuation token. Logs of entire pages are costly and expose private data. Compare page boundaries and query versions first, then look for targeted change evidence during that interval.

**Verification.** Start with a traversal ID, safe query fingerprint, redacted boundary identifiers, result count and snapshot version where relevant. Correlate existing change history when available. State what cannot be reconstructed before requesting targeted samples. Avoid routine full payload, token or per-row logging.

## P16

**Commit out of order.** A sequence assigns 101 before 102, but 102 can commit first. A consumer that reads 102 and saves it never asks for 101 again. Every query was correct and the row is in the table. A rolled-back 101 leaves a harmless permanent gap, so a missing number alone cannot tell the two apart. Transaction start times and the consumer’s own last run time have the same flaw.

**Verification.** Hold the first writer open past a poll, then commit it. Repeat with a rollback and require progress past the gap. Compare delivered IDs with the table after all writers finish.

Choose how a position becomes safe to pass:

- **Counter row.** Keep one counter per feed, such as per tenant. Increment it in the transaction that inserts the event. Writers to that feed then wait for each other.
- **Database log.** Read changes in commit order.
- **Oldest open transaction.** Store the writing transaction’s ID and stop below the oldest one still running. Read the rows and that bound from one snapshot. In PostgreSQL order and resume by 64-bit `xid8` transaction ID (`pg_current_xact_id()` compared against `pg_snapshot_xmin(pg_current_snapshot())`, not 32-bit wrapping `xmin`), then row ID. Resuming by row ID alone can still skip a row.

Rereading a recent window with deduplication only covers transactions shorter than the window.
