# Replicas and live sessions

Open an ID for the case and verification steps.

## Replace a process

Use when routing, local state or affinity changes. Skip an isolated job retry.

**Trade-off.** Sticky routing improves locality but can conceal lost state.

- [ ] [R01 · Replace a replica](replicas-guide.md#r01) — Kill one process without cleanup, then start two. Verify acknowledged state survives and scheduled jobs do not double.
- [ ] [R02 · Switch replicas](replicas-guide.md#r02) — Alternate a test session across A, B and A. Compare protected results, session lookup and build configuration.
- [ ] [R03 · Break affinity](replicas-guide.md#r03) — Move a busy client off its preferred replica. Compare correctness and per-replica load before and after rebalancing.

## Drain safely

Use when startup, withdrawal, health probes or replacement capacity changes. Skip in-process computations without rollout impact.

**Trade-off.** Fast restarts remove broken processes but can amplify a shared dependency failure.

- [ ] [R04 · Match health probes](replicas-guide.md#r04) — Simulate cold start, unready service and local deadlock. Verify each probe triggers the appropriate action.
- [ ] [R05 · Test restart load](replicas-guide.md#r05) — Slow one shared store. Count restarts, cold misses and reconnects. Verify recovery after the dependency returns.
- [ ] [R06 · Budget overlap](replicas-guide.md#r06) — Warm replacements while old processes drain. Measure ready capacity after the additional loss required by the target.
- [ ] [R07 · Race shutdown](replicas-guide.md#r07) — Send work through a stale route during shutdown. Kill midway. Verify each accepted request completes or resumes.

## Resume live edits

Use when connections carry incremental updates and can disconnect. Skip disposable presence without durable history.

**Trade-off.** More history extends replay. Compaction requires an authorized snapshot and resume point.

- [ ] [R08 · Locate socket ownership](replicas-guide.md#r08) — Kill the socket owner. Reconnect elsewhere. Measure catch-up load and check whether the original connection was transferable.
- [ ] [R09 · Identify durable edits](replicas-guide.md#r09) — Evict caches and crash before and after acknowledgement. Recover saved edits from authoritative history separately from presence.
- [ ] [R10 · Track contiguous progress](replicas-guide.md#r10) — Acknowledge edit 43 while 42 is missing. Hold the cursor at 41. Retry 43 and require its original position.
- [ ] [R11 · Bridge replay and live](replicas-guide.md#r11) — Write during the replay-to-live handoff. Deliver overlap twice and disconnect again. Compare with authoritative history.
- [ ] [R12 · Resume after compaction](replicas-guide.md#r12) — Resume behind compaction. Load a snapshot and later edits. Retry an edit already in the snapshot without applying it twice.
