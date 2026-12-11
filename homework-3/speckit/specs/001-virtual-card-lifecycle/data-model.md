# Data Model: Virtual Card Lifecycle

## Card
| Field | Type | Rules |
|---|---|---|
| card_id | UUIDv7 | PK |
| customer_id | UUID | FK to customer (external), indexed |
| type | enum MULTI_USE, SINGLE_USE | immutable |
| status | enum ACTIVE, FROZEN, COMPLIANCE_HOLD, CLOSED, EXPIRED | state machine |
| frozen_by | enum CARDHOLDER, OPS, null | who froze it |
| pan_token | string | vault reference, never shown |
| last4 | char(4) | digits only |
| expiry_month / expiry_year | smallint | |
| currency | char(3) | ISO 4217 |
| nickname | varchar(40) | optional, stripped of control chars |
| version | int | optimistic lock |
| created_at / updated_at / closed_at | timestamptz UTC | |

### State machine
| From | To | Actor | Extra |
|---|---|---|---|
| ACTIVE | FROZEN | cardholder, ops | |
| FROZEN | ACTIVE | cardholder (if frozen_by=CARDHOLDER, SCA), ops | |
| ACTIVE/FROZEN | COMPLIANCE_HOLD | compliance_officer | reason code |
| COMPLIANCE_HOLD | ACTIVE/FROZEN | compliance_officer | four-eyes approval |
| ACTIVE/FROZEN/COMPLIANCE_HOLD | CLOSED | cardholder (SCA; not from HOLD), ops, system | terminal |
| ACTIVE/FROZEN | EXPIRED | system | terminal |

Same-state requests (FROZEN → FROZEN) are idempotent no-ops.

## CardLimits
card_id (PK/FK), per_txn_minor, daily_minor, monthly_minor (int64, nullable = product default),
blocked_mcc (text[] of 4-digit codes), version. Invariant: per_txn ≤ daily ≤ monthly ≤ product ceiling.

## SpendCounter
card_id, period (DAY/MONTH), period_start (date, card's timezone = UTC), spent_minor. Unique (card_id, period, period_start).

## Transaction (read model fed by processor webhooks)
txn_id, card_id, processor_ref (unique), amount_minor, currency, merchant_name, mcc,
status (PENDING, POSTED, DECLINED, REVERSED), decline_reason, created_at.

## AuditEvent
event_id (UUIDv7), seq (bigint, monotonic), occurred_at, actor_id, actor_role, action,
card_id, customer_id, before (jsonb, masked), after (jsonb, masked), reason_code,
request_id, idempotency_key, prev_hash, hash. No UPDATE/DELETE privileges.

## ApprovalRequest
approval_id, action (LIFT_HOLD, RAISE_LIMIT_ABOVE_CEILING), card_id, payload, requested_by,
approved_by, status (PENDING, APPROVED, REJECTED, EXPIRED), expires_at (24 h).
Constraint: approved_by ≠ requested_by.

## IdempotencyRecord
key, actor_id, request_hash, response_status, response_body, expires_at. PK (actor_id, key).

## OutboxEvent
id, topic, payload, created_at, published_at.
