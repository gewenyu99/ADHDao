# Delivery and recovery · Playbook

Constructive design flows for leased workers, transactional outboxes, fenced output publishing and stream checkpoints backing [Delivery and recovery](delivery.md) and [Delivery and recovery cases](delivery-guide.md).

## Fenced lease worker lifecycle

1. **Claim with a monotonic attempt token:** Never authorize renewals or completions by worker name alone — a worker can lose a lease and reclaim the same job later ([L10](delivery-guide.md#l10)). Increment `attempt = attempt + 1` atomically in the claim write (`UPDATE ... SET owner = $1, attempt = attempt + 1, lease_until = clock_timestamp() + $2 WHERE ... RETURNING attempt`).
2. **Enforce fencing at every state transition and external sink:**
   - **Row lock before clock check inside one explicit transaction:** In PostgreSQL, `now()` stays fixed at transaction start and a single-statement `clock_timestamp()` check can evaluate before waiting on a row lock. Inside one explicit `BEGIN ... COMMIT` transaction, lock the job row first (`SELECT ... FOR UPDATE`), then execute the guarded renewal/completion write (`UPDATE ... WHERE id = $id AND attempt = $attempt AND lease_until > clock_timestamp()`) in the next statement and verify `rows_affected = 1` ([L10](delivery-guide.md#l10), [L01](delivery-guide.md#l01)).
   - **Per-attempt output paths:** Write external artifacts to `outputs/<job_id>/attempt-<attempt>` and publish by recording that path inside the guarded completion write so a slow stale attempt can never overwrite published bytes ([L11](delivery-guide.md#l11)). Clean up only outputs belonging to lost attempts.
3. **Commit before acknowledging and quarantine poison jobs:**
   - **Safe acknowledgement boundary:** Acknowledge a queue delivery only *after* committing the durable work and receipt, and ensure crash-before-ack redelivery is idempotent so neither silent loss nor duplicate side effects occur ([L02](delivery-guide.md#l02)).
   - **Poison-job quarantine:** Cap retry attempts with backoff, move permanently malformed jobs into an inspectable dead-letter record with reason and owner so unrelated work keeps draining, and verify repair-plus-replay idempotency under the original ID ([L03](delivery-guide.md#l03)).
4. **Bound renewal:** Heartbeat with room for one slow renewal, tie it to progress and cap total hold time so a hung handler gives up the job ([L15](delivery-guide.md#l15)). Stop starting effects as soon as a renewal is refused.

## Outbox, delta ordering and stream recovery

- **Transactional outbox + relay:** Commit business state and an outbox row in the same local transaction ([L04](delivery-guide.md#l04), [G15](guarantees-guide.md#g15)). Alert on oldest pending outbox age (`SELECT COALESCE(EXTRACT(EPOCH FROM (clock_timestamp() - MIN(created_at))) * 1000, 0) AS oldest_unprocessed_age_ms FROM outbox_events WHERE processed_at IS NULL;` backed by a partial index `ON outbox_events (created_at) WHERE processed_at IS NULL`) rather than queue emptiness, and reconcile accepted, published and applied effect IDs independently over closed windows ([L06](delivery-guide.md#l06), [C10](capacity-guide.md#c10)).
- **Outliving provider deduplication:** Track the provider’s deduplication retention window explicitly. When a delayed retry exceeds it, query durable provider status before resending or escalate to a named owner with an explicit loss-vs-duplicate decision ([L07](delivery-guide.md#l07)).
- **Versioned deltas vs. snapshots:** Carry explicit sequence numbers for non-commutative deltas and refuse to advance past gaps; reject stale deltas after a newer complete snapshot has been applied ([L05](delivery-guide.md#l05)).
- **Contiguous checkpoints & isolated subscriber replay:** Commit a consumer’s durable resume offset only up to the highest contiguous completed offset per partition — never the highest fetched offset ([L08](delivery-guide.md#l08), [C39](capacity-guide.md#c39)). Keep independent subscribers’ positions isolated so replaying a read projection never re-triggers side-effecting consumers ([L09](delivery-guide.md#l09)).

## Outbox monitoring and recovery

Choose the signals for the relay you run ([L04](delivery-guide.md#l04), [L12](delivery-guide.md#l12), [L14](delivery-guide.md#l14)):

| Question | Polling relay | CDC relay |
| --- | --- | --- |
| What records progress? | A row marked after the broker confirms | A saved position in the database log |
| What shows a stuck event? | Age of the oldest unconfirmed row, including claimed and delayed rows | Delay from commit to broker for a known event, and a saved position that moves |
| What can repeat an event? | A crash after the broker confirms and before the row is marked | A crash after the broker confirms and before the position is saved |
| What fills the disk? | Pending rows, and published rows that are never deleted | Outbox rows. On PostgreSQL, also the log a slot holds for a slow, stopped or idle connector. MySQL may delete the log first, which leaves a gap to rebuild instead |
| What if history is gone? | Rebuild events from the business tables | Take a new snapshot or rebuild from the tables, then resume from a known position |

- **Watch each consumer:** Publication ends at the broker. Give every required effect its own progress, deadline and alert, and compare due changes with receipts by ID ([L13](delivery-guide.md#l13), [L06](delivery-guide.md#l06)).
- **Keep it small:** One destination may need only a worker that sends straight from the outbox. Add a broker for independent consumers or replay ([G08](guarantees-guide.md#g08)).
- **Return failed work slowly:** Fix the cause, settle uncertain effects, redrive a sample under the original IDs, then raise the rate while new work stays on time ([L16](delivery-guide.md#l16)).

## Prior art

- **Martin Kleppmann (2016):** *"How to do distributed locking"* — demonstrates why time-based leases fail under GC/network pauses and why storage layers must enforce monotonically increasing fencing tokens.
- **PostgreSQL `FOR UPDATE SKIP LOCKED` job queues (River, Oban, Graphile Worker):** Database-backed worker queues combining transactional enqueueing with non-blocking concurrent job claiming.
- **Debezium Outbox Event Router:** Transactional outbox pattern turning committed database outbox rows into at-least-once broker events via logical WAL streaming without dual-write crashes.
- **Apache Kafka Consumer Groups & Offset Commits:** Separation of partition ownership, fetched vs. committed contiguous offsets, and independent consumer-group replay for isolated projection rebuilds.
