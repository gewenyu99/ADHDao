# Product behavior

Open an ID for the case and verification steps.

## Mutable links

Use when short links can be edited, revoked or reused. Skip permanent immutable destinations.

**Trade-off.** Cached redirects save lookups. A client that never revalidates may miss an urgent takedown.

- [ ] [U01 · Race an alias](product-flows-guide.md#u01) — Claim the same code for two destinations. One wins and the loser cannot change its target.
- [ ] [U02 · Disable a cached link](product-flows-guide.md#u02) — Warm browser, edge and application caches. Edit then disable the link. Measure the last stale redirect.

## Fan-out

Use when one publication populates many timelines or inboxes. Skip a single independent recipient.

**Trade-off.** Pushing reduces read work. Pulling shifts the cost to active readers and makes merging necessary.

- [ ] [U03 · Price a large audience](product-flows-guide.md#u03) — Compare recipients times publish rate with spare writes. Test a burst against its visibility deadline.
- [ ] [U04 · Move a publisher](product-flows-guide.md#u04) — Switch from push to pull mid-post. Each eligible reader sees one current copy in order.

## Scheduled messages

Use when consent, time or eligibility can change before delivery. Skip work that never sends anything.

**Trade-off.** A last-minute check narrows the race. It cannot retract a message the provider already accepted.

- [ ] [U05 · Withdraw permission](product-flows-guide.md#u05) — Opt out in the queue, then repeat during provider acceptance. Check the send decision in both runs.
- [ ] [U06 · Cross a clock change](product-flows-guide.md#u06) — Schedule a missing local time and a repeated one. Count deliveries against the chosen policy.

## Multipart uploads

Use when uploads resume across restarts or publish a shared revision. Skip one immutable request with no resume or conflict.

**Trade-off.** Large parts reduce calls and raise retry bytes. Conditional publication needs durable revision history.

- [ ] [U07 · Resume a changed source](product-flows-guide.md#u07) — Alter the last part while paused. Reject a file assembled from two source versions.
- [ ] [U08 · Lose the finish reply](product-flows-guide.md#u08) — Complete the object, drop the reply, then publish a competing edit. Preserve the newer revision.

## Live cursors

Use when a client stores progress or cannot see every event. Skip a replaceable view with no incremental replay.

**Trade-off.** A server checkpoint can hide filtered positions but must still distinguish actual loss.

- [ ] [U09 · Resume across hidden items](product-flows-guide.md#u09) — Hide event 42 and deliver 43. Repeat with an actually missing, visible 42.
- [ ] [U10 · Crash before saving position](product-flows-guide.md#u10) — Persist the edit, then stop before checkpointing. Restart the same device and a second device.
