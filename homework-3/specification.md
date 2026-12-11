# Virtual Card Lifecycle Specification

> Ingest the information from this file, implement the Low-Level Tasks, and generate the code that will satisfy the High and Mid-Level Objectives.

| | |
|---|---|
| **Version** | 1.0 (2026-12-11) |
| **Status** | Ready for implementation |
| **Domain** | Card issuing: virtual debit cards for a regulated EU e-money/bank issuer |
| **Drafted with** | GitHub Spec Kit 1.4.6. Source artifacts in [`speckit/`](speckit/specs/001-virtual-card-lifecycle/). IDs `FR-xxx`, `SC-xxx`, `T0xx` trace back to them |
| **Governing rules** | [`speckit/.specify/memory/constitution.md`](speckit/.specify/memory/constitution.md), [`agents.md`](agents.md), [`.claude/rules/`](.claude/rules/) |

---

## 1. High-Level Objective

- **Let verified customers issue and control virtual cards (issue, freeze/unfreeze, limits, transaction view, close) safely and instantly, while giving ops and compliance a masked, fully audited, four-eyes-controlled view of every change.**
- **Scope boundary:** this service owns virtual card *state, limits, spend counters, and audit*. It does not own card numbers (vault/processor), customer identity/KYC, payment settlement, disputes, or physical cards.

### Stakeholders

| Stakeholder | Needs from this feature |
|---|---|
| Cardholder (end-user) | Self-service control and instant freeze; trust that card data is safe |
| Support agent | Answer "why was my card declined?" without seeing sensitive data |
| Ops analyst | Act on fraud signals (freeze), request exceptional limit changes |
| Compliance officer | Place/lift compliance holds, approve exceptions, export provable audit trail |
| Issuer processor (system) | Sub-50 ms authorization decision on card state and limits |
| Finance / internal audit | Reconcile every state change with an audit record |

---

## 2. Mid-Level Objectives

Each objective is **observable**: it says what is true in the world when it succeeds and how we check it (§9).

| ID | Objective (observable outcome) | Spec Kit FR | Priority |
|---|---|---|---|
| **MO-1** | A verified cardholder can issue a multi-use or single-use virtual card and use it within 30 s; caps of 10 multi-use / 5 unused single-use cards are enforced. | FR-001, FR-002 | P1 |
| **MO-2** | A cardholder can freeze a card and new authorizations are declined within 5 s (p99); unfreeze requires fresh SCA and is blocked while a compliance hold is active. Only state-machine transitions are possible. | FR-005, FR-006 | P1 |
| **MO-3** | Per-transaction, daily, monthly, and merchant-category limits set by the cardholder are enforced on every authorization with exact integer arithmetic; exceeding the product ceiling requires four-eyes approval. | FR-007, FR-008 | P2 |
| **MO-4** | A cardholder can view a stable, cursor-paginated, newest-first history of authorizations with status and decline reason. | FR-009 | P2 |
| **MO-5** | No full PAN or CVV ever appears in the service's storage, logs, errors, metrics or responses; full details are reachable only via a 60-second, single-use vault reveal token after SCA. | FR-003, FR-004, FR-014 | P1 |
| **MO-6** | Every state change, limit change, and staff view produces an immutable, hash-chained audit event in the same transaction; compliance can export a verifiable trail; events are kept 7 years. | FR-012, FR-013, FR-015 | P1 |
| **MO-7** | Retried or concurrent writes never create duplicates or silently overwrite each other. | FR-010, FR-011 | P1 |
| **MO-8** | Staff see only masked data within their role; high-risk ops actions need two different people (requester ≠ approver). | FR-008 + constitution V | P2 |

---

## 3. Non-Functional & Policy Requirements

All numbers are **assumed targets** for a mid-size issuer (2 M customers, 5 M cards, 20 M authorizations/month). The reasoning for each is in the "Why" column and in [README › Rationale](README.md#rationale).

### 3.1 Performance and capacity

| ID | Metric | Target | Why |
|---|---|---|---|
| NFR-P1 | Authorization check (`/internal/v1/authorizations/check`) server time | p50 ≤ 15 ms, **p99 ≤ 50 ms** | Card networks allow ~1–2 s end-to-end; processor + network take most of it, so the issuer decision must be tiny |
| NFR-P2 | Authorization throughput | 500 TPS sustained, 1 500 TPS burst (60 s) | 20 M/month ≈ 8 TPS average; ×10 daily peak, ×6 Black-Friday headroom |
| NFR-P3 | Cardholder reads (card list, card, transactions page) | **p95 ≤ 200 ms**, p99 ≤ 400 ms | Feels instant in a mobile banking app |
| NFR-P4 | Cardholder writes (freeze, unfreeze, limits, close) | p95 ≤ 500 ms, p99 ≤ 1 s | Includes DB transaction + audit write |
| NFR-P5 | Card issuance (includes processor call) | p95 ≤ 1.5 s, p99 ≤ 3 s | Dominated by external processor latency |
| NFR-P6 | Freeze → authorization decline (time-to-consistency) | **p99 ≤ 5 s**, cache TTL hard cap 5 s | Fraud-loss window; matches SC-002 |
| NFR-P7 | Read-after-write for the acting cardholder | Immediate (reads served from primary for 10 s after own write) | Avoids "I froze it but app says active" |
| NFR-P8 | Pagination | Cursor-based, default 50, **max 100** items/page; no offset paging | Stable under concurrent inserts, bounded query cost |
| NFR-P9 | Audit export | ≤ 31-day range per job, ≤ 1 M events, completes ≤ 60 s, async job | Keeps export off the request path |
| NFR-P10 | Background jobs | Outbox relay lag p99 ≤ 1 s; reconciliation of the previous day finishes by 02:00 UTC | Feeds NFR-P6 and daily compliance checks |

### 3.2 Rate limits

| Endpoint group | Limit (per customer unless stated) | On breach |
|---|---|---|
| Card issuance | 5 / hour, 20 / day | `429 RATE_LIMITED` + `Retry-After`; audit `RATE_LIMIT_HIT` |
| Reveal token | 10 / hour | `429`; 3 breaches in 24 h → ops alert |
| Freeze/unfreeze | 30 / hour | `429` (freeze is **never** rate-limited below 10/hour so safety is preserved) |
| Reads | 60 / minute | `429` |
| Ops lookups | 300 / hour per staff member | `429`; alert on > 3× the staff member's normal rate |

### 3.3 Reliability

| ID | Requirement |
|---|---|
| NFR-R1 | Availability: authorization check 99.95 %/month; other endpoints 99.9 %/month |
| NFR-R2 | RPO 0 (synchronous replica), RTO 15 min |
| NFR-R3 | **Fail closed**: if card state or limits can't be read from cache or DB, authorization returns `DECLINE / SYSTEM_UNAVAILABLE` |
| NFR-R4 | Processor calls: timeout 2 s, at most 2 retries with exponential backoff + jitter, **same processor idempotency key**; circuit breaker opens after 50 % errors over 20 calls |
| NFR-R5 | Graceful degradation: when the processor is down, issuance returns `503 PROCESSOR_UNAVAILABLE`; freeze still succeeds locally (authorization path is ours) |

### 3.4 Security and privacy

| ID | Requirement |
|---|---|
| NFR-S1 | PCI DSS v4.0 scope reduction: PAN/CVV never enter this service (MO-5) |
| NFR-S2 | TLS 1.2+ everywhere; mTLS for processor ↔ service; webhook HMAC signatures verified with 5-min replay window |
| NFR-S3 | Encryption at rest (AES-256, KMS-managed keys) for DB, backups, exports |
| NFR-S4 | AuthN via existing identity provider (OIDC JWT, 15-min access tokens); SCA freshness ≤ 5 min for reveal, unfreeze, close, limit raise |
| NFR-S5 | GDPR: data minimisation (no name/email stored here, only `customer_id`); audit exports pseudonymised |
| NFR-S6 | Secrets only from a secrets manager; none in code, env files, or logs |

### 3.5 Audit and logging

| ID | Requirement |
|---|---|
| NFR-A1 | Audit event written **in the same DB transaction** as the change it describes |
| NFR-A2 | Append-only table; app role has INSERT/SELECT only; hash chain `hash = SHA-256(prev_hash ‖ canonical_json(event))`; daily anchor hash written to WORM storage |
| NFR-A3 | Retention 7 years (decided in Spec Kit clarify session, 2026-12-11) |
| NFR-A4 | Application logs: JSON, `request_id`, `actor_id`, `card_id`; redaction filter removes any 13–19-digit sequence that passes a Luhn check, plus `cvv`, `pan`, `token` keys; 30-day log retention |

---

## 4. Implementation Notes

### 4.1 Data handling rules

| Data | Classification | Where it may live | Shown to |
|---|---|---|---|
| PAN, CVV | PCI sensitive | **Vault/processor only** | Cardholder only, via reveal token, rendered by the vault SDK |
| `pan_token` | Internal secret | DB column, never in API responses or logs | Nobody |
| `last4`, expiry | Low | DB, responses, audit | Cardholder, staff |
| `customer_id`, `card_id` | Pseudonymous IDs | Everywhere | Cardholder, staff |
| Merchant name, MCC, amounts | Transaction data | DB, responses | Cardholder, staff with role |
| Reason codes, staff notes | Internal | DB, audit | Staff only; notes limited to 500 chars, no free-text card data (validated) |

### 4.2 Money

- Amounts are `amount_minor: int64` plus `currency: ISO 4217 alpha-3`. JSON shape: `{"amount_minor": 1999, "currency": "EUR"}` = €19.99.
- **No floats** anywhere in code, DB (`BIGINT`), or JSON. Decimal strings are allowed only in display formatting.
- A limit and the authorization it is compared to must have the same currency. If they differ → `DECLINE / CURRENCY_MISMATCH` (FX is out of scope).
- Limits are `null` (= product default) or `0 < x ≤ product ceiling`. Product ceilings (assumed): per-transaction €5 000, daily €10 000, monthly €25 000.

### 4.3 IDs, time, formats

- IDs: UUIDv7 (time-ordered) for `card_id`, `event_id`, `approval_id`. Never expose DB sequence numbers.
- Time: UTC everywhere, RFC 3339 with `Z`. Spend periods: day = UTC calendar day, month = UTC calendar month.
- MCC: 4-digit string, `^[0-9]{4}$`, max 50 blocked per card.
- Nickname: 1–40 chars, Unicode letters, digits, space, `-_'`; anything else → `422 NICKNAME_INVALID`. It is also rejected if it contains 12 or more digits (stops users storing card numbers in it).

### 4.4 Idempotency

- Every `POST`/`PUT` requires `Idempotency-Key: <UUID>`. Missing → `400 IDEMPOTENCY_KEY_REQUIRED`.
- Scope `(actor_id, key)`, TTL 24 h, stored in the **same transaction** as the effect together with a SHA-256 hash of the canonical request body.
- Same key + same body → replay the stored status and body (header `Idempotent-Replayed: true`). Same key + different body → `409 IDEMPOTENCY_CONFLICT`. Same key still in progress → `409 REQUEST_IN_PROGRESS`.
- Re-sending a request that is already true (e.g. freezing a FROZEN card) is a successful **no-op**: `200` with the current card and **no new audit event**.

### 4.5 Concurrency

- `cards.version` and `card_limits.version`; updates require `If-Match: "<version>"`. A mismatch → `412 PRECONDITION_FAILED` with the current version in the body.
- Missing `If-Match` on an update → `428 PRECONDITION_REQUIRED`. Freeze is the exception: it is accepted without `If-Match` so that a cardholder in a panic can always freeze.
- Spend counters: one atomic `UPDATE spend_counters SET spent = spent + :amt WHERE card_id = :id AND spent + :amt <= :limit`. Zero rows updated → decline. No read-modify-write.

### 4.6 Card state machine

```
             ┌──────── freeze (holder/ops) ───────┐
 issue ──► ACTIVE                                FROZEN
             └──◄── unfreeze (holder+SCA if frozen_by=holder; ops) ──┘
 ACTIVE/FROZEN ── compliance-hold (compliance) ──► COMPLIANCE_HOLD
 COMPLIANCE_HOLD ── lift (four-eyes approval) ──► previous state (ACTIVE or FROZEN)
 ACTIVE/FROZEN ── close (holder+SCA, ops, system) ──► CLOSED   (terminal)
 COMPLIANCE_HOLD ── close (ops/compliance only) ──► CLOSED
 ACTIVE/FROZEN ── expiry date passed (system) ──► EXPIRED (terminal)
 SINGLE_USE + first APPROVED auth ──► CLOSED (system, reason SINGLE_USE_CONSUMED)
```

Any other transition → `409 INVALID_STATE_TRANSITION`, with no change and an audit event `TRANSITION_REJECTED` (for staff actors only, so cardholders' retries don't flood the log).

### 4.7 Error semantics

```json
{ "error": { "code": "CARD_UNDER_REVIEW", "message": "This card is under review. Contact support.", "request_id": "req_01J..." } }
```

| HTTP | Codes |
|---|---|
| 400 | `VALIDATION_ERROR`, `IDEMPOTENCY_KEY_REQUIRED`, `INVALID_CURSOR` |
| 401 | `UNAUTHENTICATED`, `SCA_REQUIRED` |
| 403 | `FORBIDDEN`, `SELF_APPROVAL_FORBIDDEN` |
| 404 | `CARD_NOT_FOUND` (also used for *other customers'* cards, so card IDs can't be discovered by guessing) |
| 409 | `INVALID_STATE_TRANSITION`, `CARD_UNDER_REVIEW`, `CARD_LIMIT_REACHED`, `IDEMPOTENCY_CONFLICT`, `REQUEST_IN_PROGRESS` |
| 412 / 428 | `PRECONDITION_FAILED` / `PRECONDITION_REQUIRED` |
| 422 | `LIMIT_INVALID`, `LIMIT_ABOVE_CEILING`, `NICKNAME_INVALID`, `MCC_INVALID` |
| 429 | `RATE_LIMITED` |
| 502 / 503 | `PROCESSOR_ERROR` / `PROCESSOR_UNAVAILABLE` |

Authorization decline reasons: `CARD_FROZEN`, `CARD_UNDER_REVIEW`, `CARD_CLOSED`, `CARD_EXPIRED`, `LIMIT_EXCEEDED_TXN`, `LIMIT_EXCEEDED_DAILY`, `LIMIT_EXCEEDED_MONTHLY`, `MCC_BLOCKED`, `CURRENCY_MISMATCH`, `SINGLE_USE_CONSUMED`, `SYSTEM_UNAVAILABLE`.

Messages never contain card data, internal hostnames, SQL, or stack traces.

### 4.8 Roles and permissions

| Action | cardholder | support_agent | ops_analyst | compliance_officer | system |
|---|---|---|---|---|---|
| Issue / close own card | ✅ (+SCA for close) | | | | |
| Freeze | ✅ own | | ✅ reason | ✅ reason | |
| Unfreeze | ✅ own, if frozen_by=holder, +SCA | | ✅ if frozen_by=ops | ✅ | |
| Set limits ≤ ceiling | ✅ own | | | | |
| Raise above ceiling | | | request | approve (≠ requester) | |
| View card (masked) | ✅ own | ✅ (audited) | ✅ (audited) | ✅ (audited) | |
| Compliance hold / lift | | | request lift | place; approve lift (≠ requester) | |
| Audit export | | | | ✅ | |
| Authorization check / webhooks | | | | | ✅ (mTLS) |

Default deny. Ownership is always resolved server-side from the token's `customer_id`, never from request input.

---

## 5. Context

### 5.1 Beginning context (before work starts)

| Item | State |
|---|---|
| Repository | Empty service repo with `README.md`; Python 3.12, `uv`, Docker available |
| Identity provider | Existing OIDC IdP issuing JWTs with `sub`, `customer_id`, `roles`, `auth_time`, `acr` (SCA level) |
| Issuer processor + vault | Existing PCI DSS Level 1 vendor. APIs: `POST /cards` (returns `pan_token`, `last4`, expiry), `POST /cards/{token}/reveal-tokens`, outbound webhooks, and a real-time call to our authorization-check endpoint |
| Notification service | Existing; accepts `card.*` events from our outbox topic |
| Infrastructure | PostgreSQL 16 (primary + sync replica), Redis 7, Kubernetes, KMS, secrets manager, WORM object storage bucket |
| Data | No card tables. Fixtures: customers `cust-001` (verified), `cust-002` (verified, already has 10 cards), `cust-003` (unverified); staff `ops-a`, `comp-a`, `comp-b`, `support-a` |
| Spec artifacts | `speckit/` (constitution, spec, plan, research, data model, contracts, tasks, analysis) |

### 5.2 Ending context (when all tasks are done)

| Item | State |
|---|---|
| Source | `src/cards/{domain,services,api,infra,observability,jobs}/` per §6 |
| Database | Migrations `0001_init` (8 tables) and `0002_audit_retention`; app DB role has no UPDATE/DELETE on `audit_events` |
| API | Cardholder `/v1/cards/**`, ops `/v1/ops/**`, internal `/internal/v1/**`; OpenAPI 3.1 at `docs/openapi.yaml` |
| Jobs | Outbox relay, single-use expiry sweeper, daily reconciliation, audit export worker |
| Tests | `tests/{unit,integration,contract,security,perf}`; ≥ 85 % line coverage on `domain/` and `services/`; all edge cases in §7 have a named test |
| Observability | Dashboards + alerts for every NFR-P/NFR-R target |
| Docs | `docs/runbooks/{freeze-propagation,processor-outage,audit-chain-break}.md`, updated `README.md` |
| Compliance evidence | Sample audit export with verified chain; reconciliation report showing 0 unmatched changes |

---

## 6. Low-Level Tasks

Format follows the course template. Every task lists its **objective**, the **Spec Kit task(s)** it implements, and **acceptance criteria (AC)** an implementer can check off. Tasks are ordered so dependencies come first.

### Group A: Foundations

### 1. Money value object
**Objective:** MO-3, MO-7 · **Spec Kit:** T004

What prompt would you run to complete this task?
> Create an immutable `Money` value object for a card-issuing service. Integer minor units + ISO 4217 currency, no floats anywhere. Include tests.

What file do you want to CREATE or UPDATE?
`src/cards/domain/money.py`, `tests/unit/test_money.py`

What function do you want to CREATE or UPDATE?
`class Money` (`__add__`, `__sub__`, comparisons, `from_minor`, `to_display`), `CurrencyMismatchError`

What are details you want to add to drive the code changes?
- `amount_minor: int` in the int64 range; reject `float` and `bool` at construction (`TypeError`).
- Currency is validated against an ISO 4217 allow-list; arithmetic across currencies raises `CurrencyMismatchError`.
- Overflow beyond int64 raises; no silent wraparound.

**AC:** ☐ `Money(19.99, "EUR")` raises `TypeError` ☐ EUR + USD raises ☐ Hypothesis test: add/sub is associative and never loses a minor unit ☐ mypy --strict clean

### 2. Error catalogue and envelope
**Objective:** MO-5 · **Spec Kit:** T005

What prompt would you run to complete this task?
> Implement a domain error catalogue and a FastAPI exception handler that maps it to the JSON error envelope in §4.7. No card data or stack traces in responses.

What file do you want to CREATE or UPDATE?
`src/cards/domain/errors.py`, `src/cards/api/errors.py`

What function do you want to CREATE or UPDATE?
`class DomainError(code, http_status, safe_message)`, `register_error_handlers(app)`

What are details you want to add to drive the code changes?
- One subclass per code in §4.7. Messages are static strings (no f-strings with user input).
- Unknown exceptions → `500 INTERNAL_ERROR` with `request_id` only; the full exception goes to logs through the redactor (Task 3).

**AC:** ☐ Every code in §4.7 has a class and a test ☐ Contract test: 500 body has exactly `code`, `message`, `request_id`

### 3. Redacting structured logger
**Objective:** MO-5 · **Spec Kit:** T006

What prompt would you run to complete this task?
> Configure structlog JSON logging with a redaction processor that removes PAN-like data, CVV and tokens before any sink.

What file do you want to CREATE or UPDATE?
`src/cards/observability/logging.py`, `tests/security/test_redaction.py`

What function do you want to CREATE or UPDATE?
`configure_logging()`, `redact_processor(logger, method, event_dict)`

What are details you want to add to drive the code changes?
- Mask any 13–19 digit run (also with spaces or dashes) that passes Luhn → `[REDACTED_PAN]`.
- Drop keys `pan`, `cvv`, `cvc`, `pan_token`, `reveal_token`, `authorization` at any nesting depth.
- Also applied to exception messages and `extra` fields. Redaction must not crash logging: on error, log `[REDACTION_FAILED]`.

**AC:** ☐ 20 PAN formats in fixtures are all redacted ☐ Non-Luhn 16-digit order numbers are **not** redacted ☐ Nested dict/list redaction tested ☐ Logging p99 overhead < 0.2 ms

### 4. Card state machine
**Objective:** MO-2 · **Spec Kit:** T007, T044

What prompt would you run to complete this task?
> Implement the virtual card state machine from §4.6 as pure domain code with no I/O. Return the new state or raise `InvalidStateTransition`.

What file do you want to CREATE or UPDATE?
`src/cards/domain/card.py`, `tests/unit/test_card_state_machine.py`

What function do you want to CREATE or UPDATE?
`class Card`, `Card.transition(action, actor) -> TransitionResult(new_status, is_noop)`

What are details you want to add to drive the code changes?
- Table-driven transitions: `(from_status, action, actor_role) → to_status | guard`.
- Guards: `frozen_by` rule for unfreeze; SCA flag required for holder unfreeze/close; COMPLIANCE_HOLD blocks holder actions with `CardUnderReview`.
- Same-state request → `is_noop=True`.

**AC:** ☐ Test covers every (state × action × role) combination (5 × 7 × 5 table) ☐ CLOSED and EXPIRED accept no transition ☐ Lifting a hold restores the previous state

### 5. Database schema and migrations
**Objective:** MO-6, MO-7 · **Spec Kit:** T008

What prompt would you run to complete this task?
> Create Alembic migration 0001 with tables cards, card_limits, spend_counters, transactions, audit_events, approval_requests, idempotency_records, outbox_events following data-model.md.

What file do you want to CREATE or UPDATE?
`migrations/versions/0001_init.py`, `src/cards/infra/db.py`

What function do you want to CREATE or UPDATE?
`upgrade()`, `downgrade()`, SQLAlchemy models in `src/cards/infra/models.py`

What are details you want to add to drive the code changes?
- Money columns `BIGINT NOT NULL CHECK (>= 0)`; currency `CHAR(3)`.
- `CHECK (per_txn_minor <= daily_minor AND daily_minor <= monthly_minor)` where values are not null.
- Unique `(card_id, period, period_start)` on spend_counters; unique `processor_ref` on transactions.
- `CHECK (approved_by IS NULL OR approved_by <> requested_by)`.
- No column named or shaped like `pan`/`cvv` (a schema lint test enforces this).

**AC:** ☐ Upgrade/downgrade round-trip on Testcontainers Postgres ☐ Schema lint test passes ☐ Every constrained field in data-model.md has a DB constraint

### 6. Audit service with hash chain
**Objective:** MO-6 · **Spec Kit:** T009

What prompt would you run to complete this task?
> Implement an AuditService that appends hash-chained audit events inside the caller's DB transaction.

What file do you want to CREATE or UPDATE?
`src/cards/services/audit_service.py`, `tests/integration/test_audit_chain.py`

What function do you want to CREATE or UPDATE?
`AuditService.record(session, actor, action, card, before, after, reason_code, request_ctx)`, `verify_chain(from_seq, to_seq)`

What are details you want to add to drive the code changes?
- Takes the caller's `AsyncSession`; never commits itself. Serialise chain heads with `SELECT … FOR UPDATE` on a single `audit_chain_head` row (≈ 2 ms; acceptable at the assumed write rate of < 200/s).
- `before`/`after` pass through `mask_card_snapshot()` (removes `pan_token`).
- Canonical JSON: sorted keys, no whitespace, UTC timestamps.

**AC:** ☐ If the business write rolls back, no audit row exists (test) ☐ Tampering with one row makes `verify_chain` report its `seq` ☐ 100 concurrent writers produce a gap-free chain

### 7. Idempotency middleware
**Objective:** MO-7 · **Spec Kit:** T010

What prompt would you run to complete this task?
> Implement Idempotency-Key handling as a FastAPI dependency with the semantics in §4.4, storing records in the same transaction as the effect.

What file do you want to CREATE or UPDATE?
`src/cards/infra/idempotency.py`, `tests/integration/test_idempotency.py`

What function do you want to CREATE or UPDATE?
`idempotent(endpoint)` dependency, `IdempotencyStore.begin/complete/replay`

What are details you want to add to drive the code changes?
- Insert a `PENDING` row first (unique PK), so a concurrent duplicate gets `409 REQUEST_IN_PROGRESS`.
- Store the response only for 2xx and 4xx (not 5xx, so retries after a server error can succeed).
- Purge job deletes expired rows hourly.

**AC:** ☐ The 4 cases in §4.4 are each tested ☐ 50 parallel identical requests → exactly one effect ☐ After a 5xx, a retry with the same key executes again

### 8. Optimistic locking
**Objective:** MO-7 · **Spec Kit:** T039

What prompt would you run to complete this task?
> Add version-based optimistic locking to card and limit updates using If-Match / ETag.

What file do you want to CREATE or UPDATE?
`src/cards/infra/repositories.py`, `src/cards/api/deps.py`

What function do you want to CREATE or UPDATE?
`CardRepository.update_with_version(card_id, expected_version, changes)`, `require_if_match()`

What are details you want to add to drive the code changes?
- `UPDATE … SET version = version + 1 WHERE id = :id AND version = :v`; zero rows → `PreconditionFailed(current_version)`.
- Responses include `ETag: "<version>"`. Freeze is exempt from `If-Match` (§4.5).

**AC:** ☐ Two concurrent limit updates with the same version → one 200, one 412 ☐ Missing If-Match on PUT limits → 428 ☐ Freeze without If-Match → 200

### 9. Authentication, roles, ownership, SCA
**Objective:** MO-8, MO-5 · **Spec Kit:** T011, T045

What prompt would you run to complete this task?
> Implement FastAPI dependencies for JWT auth, role checks, card ownership and SCA freshness per §4.8. Default deny.

What file do you want to CREATE or UPDATE?
`src/cards/api/deps.py`, `tests/security/test_authz_matrix.py`

What function do you want to CREATE or UPDATE?
`current_actor()`, `require_roles(*roles)`, `owned_card(card_id)`, `require_recent_sca(max_age=300)`

What are details you want to add to drive the code changes?
- `owned_card` returns 404 (not 403) for other customers' cards.
- SCA freshness comes from `auth_time` plus `acr ≥ "sca"`; otherwise `401 SCA_REQUIRED` with a `WWW-Authenticate` step-up hint.
- A route without `require_roles` fails at startup (route-registration check).

**AC:** ☐ Parametrised test of the full §4.8 matrix (every cell) ☐ Cross-customer access → 404 ☐ Startup fails if any route lacks a role declaration

### 10. Transactional outbox and relay
**Objective:** MO-2, MO-6 · **Spec Kit:** T012

What prompt would you run to complete this task?
> Implement a transactional outbox: services enqueue events in the same TX; a relay publishes them to the cache-invalidation channel and the notifications topic.

What file do you want to CREATE or UPDATE?
`src/cards/infra/outbox.py`, `src/cards/jobs/outbox_relay.py`

What function do you want to CREATE or UPDATE?
`Outbox.enqueue(session, topic, payload)`, `relay_once(batch_size=500)`

What are details you want to add to drive the code changes?
- Relay uses `FOR UPDATE SKIP LOCKED`; delivery is at-least-once; consumers dedupe by `event_id`.
- Payloads carry IDs and status only, never `pan_token`.

**AC:** ☐ Relay lag p99 ≤ 1 s at 200 events/s (NFR-P10) ☐ Killing the relay mid-batch → no lost events, duplicates tolerated

### 11. Rate limiter
**Objective:** MO-1, MO-5 · **Spec Kit:** T013

What prompt would you run to complete this task?
> Implement a Redis token-bucket rate limiter as a FastAPI dependency with the per-endpoint limits in §3.2.

What file do you want to CREATE or UPDATE?
`src/cards/infra/rate_limit.py`

What function do you want to CREATE or UPDATE?
`rate_limit(bucket: str, capacity: int, refill_per_sec: float)`

What are details you want to add to drive the code changes?
- Atomic Lua script. If Redis is unavailable: **fail open for reads, fail closed for issuance and reveal**; freeze always allowed.
- Every 429 includes `Retry-After` and writes audit `RATE_LIMIT_HIT` for issuance and reveal.

**AC:** ☐ 6th issuance within an hour → 429 ☐ Redis down: freeze 200, issue 503 ☐ Ops alert fires on 3 reveal breaches in 24 h

### Group B: Issue a card (MO-1)

### 12. Processor client
**Objective:** MO-1, MO-5 · **Spec Kit:** T014

What prompt would you run to complete this task?
> Implement an async httpx client for the issuer processor with timeouts, retries, circuit breaker and idempotency keys per NFR-R4.

What file do you want to CREATE or UPDATE?
`src/cards/infra/processor_client.py`, `tests/integration/test_processor_client.py`

What function do you want to CREATE or UPDATE?
`ProcessorClient.create_card(customer_ref, type, idempotency_key)`, `.create_reveal_token(pan_token)`

What are details you want to add to drive the code changes?
- The response model accepts only `pan_token`, `last4`, `expiry`. If the processor ever returns a `pan` field, drop it and raise the security alert metric `processor_pan_leak_total`.
- Timeout 2 s, 2 retries with jitter, the same idempotency key on every retry.

**AC:** ☐ Stub returning `pan` → field dropped, alert counter +1 ☐ Timeout → retried with the same key ☐ Breaker opens after 10 of 20 calls fail

### 13. Issue card service and endpoints
**Objective:** MO-1 · **Spec Kit:** T015, T016

What prompt would you run to complete this task?
> Implement CardService.issue_card and POST/GET /v1/cards with caps, idempotency, audit and outbox.

What file do you want to CREATE or UPDATE?
`src/cards/services/card_service.py`, `src/cards/api/cardholder.py`

What function do you want to CREATE or UPDATE?
`CardService.issue_card(actor, request)`, `list_cards(actor, cursor)`, `get_card(actor, card_id)`

What are details you want to add to drive the code changes?
- Cap check: ≤ 10 non-closed MULTI_USE and ≤ 5 unused SINGLE_USE cards, enforced under a per-customer advisory lock so that two parallel requests can't both pass.
- Order: cap check → processor create (outside the DB TX) → DB TX {insert card, default limits, audit `CARD_ISSUED`, outbox `card.issued`}.
- If the DB TX fails after the processor succeeded, enqueue a compensation `processor.cancel_card(pan_token)` and return 503. Reconciliation (Task 25) catches any leftovers.
- Unverified customer → 403 `FORBIDDEN`.

**AC:** ☐ `cust-002` (10 cards) → 409 `CARD_LIMIT_REACHED` ☐ 2 parallel issues for a customer at 9 cards → exactly one succeeds ☐ Response has `last4`, no `pan_token` ☐ p95 ≤ 1.5 s against the stub with 300 ms latency

### 14. Reveal card details token
**Objective:** MO-5 · **Spec Kit:** T017

What prompt would you run to complete this task?
> Add POST /v1/cards/{id}/reveal-token: owner + SCA ≤ 5 min, returns a processor single-use token (TTL 60 s); the service never sees the PAN.

What file do you want to CREATE or UPDATE?
`src/cards/api/cardholder.py`

What function do you want to CREATE or UPDATE?
`create_reveal_token(card_id, actor)`

What are details you want to add to drive the code changes?
- Allowed only for ACTIVE or FROZEN cards. Audit `CARD_DETAILS_REVEALED` (without the token value). Rate limit 10/h. `Cache-Control: no-store`.

**AC:** ☐ Stale SCA → 401 ☐ CLOSED card → 409 ☐ Token value absent from logs and audit (security test)

### Group C: Freeze / unfreeze (MO-2)

### 15. Freeze/unfreeze service and endpoints
**Objective:** MO-2 · **Spec Kit:** T019, T020

What prompt would you run to complete this task?
> Implement freeze/unfreeze for cardholder and ops using the state machine, audit, outbox and idempotent no-op behaviour.

What file do you want to CREATE or UPDATE?
`src/cards/services/card_service.py`, `src/cards/api/cardholder.py`, `src/cards/api/ops.py`

What function do you want to CREATE or UPDATE?
`CardService.freeze(actor, card_id, reason_code=None)`, `.unfreeze(actor, card_id)`

What are details you want to add to drive the code changes?
- Ops freeze requires `reason_code` ∈ {`FRAUD_SUSPECTED`, `CUSTOMER_REQUEST_PHONE`, `ACCOUNT_REVIEW`}. It sets `frozen_by=OPS`, after which the cardholder cannot unfreeze (`409 CARD_UNDER_REVIEW`).
- Outbox `card.state_changed` triggers cache invalidation (Task 16) and a notification.

**AC:** ☐ Freeze on a FROZEN card → 200 no-op, audit count unchanged ☐ Holder unfreeze of an ops-frozen card → 409 and audit `TRANSITION_REJECTED` ☐ Freeze p95 ≤ 500 ms

### 16. Card-state cache (fail closed)
**Objective:** MO-2 · **Spec Kit:** T021

What prompt would you run to complete this task?
> Implement a Redis read-through cache of card authorization state (status, limits, version) with a 5 s hard TTL, invalidated by the outbox, falling back to the DB and failing closed.

What file do you want to CREATE or UPDATE?
`src/cards/infra/cache.py`

What function do you want to CREATE or UPDATE?
`CardStateCache.get(card_id)`, `.invalidate(card_id)`

What are details you want to add to drive the code changes?
- Cache entries are versioned. A stale-version write (an invalidation arriving after a re-fill) must not overwrite a newer entry: compare-and-set on `version`.
- Redis miss or error → DB read with a 20 ms timeout. If that also fails, raise `StateUnavailable`, which the caller treats as a decline.

**AC:** ☐ Freeze → cached status updated ≤ 1 s p99 ☐ Redis down + DB up → correct decisions ☐ Both down → DECLINE `SYSTEM_UNAVAILABLE`

### 17. Authorization check endpoint
**Objective:** MO-2, MO-3 · **Spec Kit:** T022, T026

What prompt would you run to complete this task?
> Implement POST /internal/v1/authorizations/check (mTLS, role system) evaluating card state, currency, MCC blocks and limits, returning APPROVE/DECLINE with a reason within 50 ms p99.

What file do you want to CREATE or UPDATE?
`src/cards/api/authz_check.py`, `src/cards/services/authorization_service.py`

What function do you want to CREATE or UPDATE?
`AuthorizationService.check(card_id, amount: Money, mcc, processor_ref)`

What are details you want to add to drive the code changes?
- Evaluation order (first failure wins): status → single-use consumed → currency → MCC → per_txn → daily → monthly. The counter increments (Task 19) happen only on APPROVE.
- Idempotent by `processor_ref`: a repeated check returns the first decision and does not double-count spend.
- The decision is recorded in `transactions` as PENDING/DECLINED. Single-use + APPROVE → auto-close via outbox (Task 23).

**AC:** ☐ Each decline reason has a test ☐ Repeated `processor_ref` → same decision, spend counted once ☐ k6: p99 ≤ 50 ms at 500 TPS (Task 28)

### Group D: Limits (MO-3)

### 18. Limit validation
**Objective:** MO-3 · **Spec Kit:** T024

What prompt would you run to complete this task?
> Implement pure limit validation: per_txn ≤ daily ≤ monthly ≤ product ceiling, positive, same currency as the card, MCC format and count.

What file do you want to CREATE or UPDATE?
`src/cards/domain/limits.py`, `tests/unit/test_limits.py`

What function do you want to CREATE or UPDATE?
`CardLimits.validate(card_currency, ceilings) -> list[LimitViolation]`

What are details you want to add to drive the code changes?
- Return *all* violations at once (field-level details in the 422 body), not just the first.
- `0` is invalid (use freeze to block spending); `null` means the product default.

**AC:** ☐ Hypothesis: any accepted set satisfies the ordering ☐ Value above ceiling → `LIMIT_ABOVE_CEILING` with the ceiling in `details` ☐ 51 MCCs → 422

### 19. Set limits and atomic spend counters
**Objective:** MO-3, MO-7 · **Spec Kit:** T025

What prompt would you run to complete this task?
> Implement PUT /v1/cards/{id}/limits with If-Match, audit before/after, and atomic spend counters used by the authorization check.

What file do you want to CREATE or UPDATE?
`src/cards/services/limit_service.py`, `src/cards/api/cardholder.py`

What function do you want to CREATE or UPDATE?
`LimitService.set_limits(actor, card_id, limits, if_match)`, `SpendCounters.try_consume(card_id, amount, limits)`

What are details you want to add to drive the code changes?
- Lowering a limit below current spend is **allowed**. Remaining becomes 0 and the response includes `remaining_today_minor: 0`. Nothing already approved is reversed.
- Reversals (webhook) decrement the counter, never below 0.
- `try_consume` updates the daily and monthly rows in one statement (CTE) so they can't diverge.

**AC:** ☐ Spend 80.00, set daily 50.00 → 200, the next auth is declined `LIMIT_EXCEEDED_DAILY` ☐ 1 000 concurrent 1.00 auths against a 100.00 limit → exactly 100 approved ☐ Audit `LIMITS_CHANGED` with before/after

### 20. Four-eyes approvals
**Objective:** MO-3, MO-8 · **Spec Kit:** T033

What prompt would you run to complete this task?
> Implement ApprovalService for LIFT_HOLD and RAISE_LIMIT_ABOVE_CEILING: request, approve/reject by a different compliance officer, 24 h expiry, apply on approval atomically.

What file do you want to CREATE or UPDATE?
`src/cards/services/approval_service.py`, `src/cards/api/ops.py`

What function do you want to CREATE or UPDATE?
`ApprovalService.request(actor, action, card_id, payload, justification)`, `.decide(actor, approval_id, decision)`

What are details you want to add to drive the code changes?
- `requested_by == decided_by` → 403 `SELF_APPROVAL_FORBIDDEN` (also a DB CHECK).
- On approve: apply the change + audit `APPROVAL_GRANTED` + audit of the change itself, all in one TX. If the card's version changed since the request → the approval fails as `STALE`.
- Raise ceiling cap: at most 3× the product ceiling, even with approval.

**AC:** ☐ Self-approval → 403 ☐ Expired request cannot be approved ☐ Card changed after request → `STALE` ☐ Both people appear in the audit export

### Group E: Transactions, close, ops (MO-4, MO-6, MO-8)

### 21. Processor webhooks
**Objective:** MO-4 · **Spec Kit:** T028

What prompt would you run to complete this task?
> Implement POST /internal/v1/processor-events: verify the HMAC signature and timestamp, dedupe by processor_ref + event type, and update transaction status (POSTED/REVERSED).

What file do you want to CREATE or UPDATE?
`src/cards/api/processor_events.py`

What function do you want to CREATE or UPDATE?
`handle_processor_event(event)`

What are details you want to add to drive the code changes?
- Out-of-order events: REVERSED before POSTED is stored and reconciled; status never moves backwards (POSTED → PENDING is ignored with a warning).
- Unknown card → 202 accepted + alert (never 4xx, which would make the processor retry forever).

**AC:** ☐ Bad signature → 401, nothing stored ☐ Replay older than 5 min → 401 ☐ Duplicate event → single row

### 22. Transaction list with cursor paging
**Objective:** MO-4 · **Spec Kit:** T029

What prompt would you run to complete this task?
> Implement GET /v1/cards/{id}/transactions with an opaque cursor over (created_at DESC, id DESC), limit default 50 / max 100, and optional status filter.

What file do you want to CREATE or UPDATE?
`src/cards/api/cardholder.py`, `src/cards/infra/repositories.py`

What function do you want to CREATE or UPDATE?
`TransactionRepository.page(card_id, cursor, limit, status)`

What are details you want to add to drive the code changes?
- The cursor is base64url JSON, HMAC-signed so it can't be tampered with; bad cursor → 400 `INVALID_CURSOR`.
- Empty result → `{"items": [], "next_cursor": null}` with 200.
- Index `(card_id, created_at DESC, id DESC)`.

**AC:** ☐ 250 rows in pages of 50 with inserts during paging → no duplicates or gaps ☐ `limit=500` → clamped to 100 ☐ p95 ≤ 200 ms with 10 k rows per card

### 23. Close card and single-use auto-close
**Objective:** MO-1, MO-2 · **Spec Kit:** T031

What prompt would you run to complete this task?
> Implement close for cardholder (SCA) and ops, and the system auto-close of single-use cards after their first approved authorization; notify the processor.

What file do you want to CREATE or UPDATE?
`src/cards/services/card_service.py`, `src/cards/jobs/single_use_expiry.py`

What function do you want to CREATE or UPDATE?
`CardService.close(actor, card_id, reason)`, `on_authorization_approved(card_id)`

What are details you want to add to drive the code changes?
- Pending authorizations still settle after close; history stays readable.
- The processor `close` call happens via the outbox, with retries until acknowledged. Until then the local CLOSED state already declines authorizations.
- Unused single-use cards expire after 30 days (sweeper job).

**AC:** ☐ Close then authorization → DECLINE `CARD_CLOSED` ☐ Single-use: 1st approval → card CLOSED, 2nd → `SINGLE_USE_CONSUMED` ☐ Holder cannot close a card under COMPLIANCE_HOLD

### 24. Ops lookup, compliance hold, audited views
**Objective:** MO-8, MO-6 · **Spec Kit:** T032, T033

What prompt would you run to complete this task?
> Implement ops endpoints: masked customer card lookup (every view audited), ops freeze, compliance hold placement and lift-request flow.

What file do you want to CREATE or UPDATE?
`src/cards/api/ops.py`

What function do you want to CREATE or UPDATE?
`list_customer_cards(staff, customer_id)`, `place_compliance_hold(staff, card_id, reason_code, case_ref)`

What are details you want to add to drive the code changes?
- The response schema for staff has no `pan_token` field at all (a separate Pydantic model, not a filtered one).
- Hold requires `case_ref` (format `CASE-[0-9]{6}`). Lifting goes through Task 20.

**AC:** ☐ Each staff view writes `CARD_VIEWED_BY_STAFF` ☐ support_agent cannot place a hold (403) ☐ Response contract test: no field outside the allow-list

### 25. Audit export, reconciliation and retention
**Objective:** MO-6 · **Spec Kit:** T034, T036, T040

What prompt would you run to complete this task?
> Implement the async audit export (≤ 31 days, chain verification, signed manifest), the daily reconciliation job, and migration 0002 enforcing append-only grants and 7-year partitions.

What file do you want to CREATE or UPDATE?
`src/cards/jobs/audit_export.py`, `src/cards/jobs/reconciliation.py`, `migrations/versions/0002_audit_retention.py`

What function do you want to CREATE or UPDATE?
`export_audit(range, requested_by)`, `reconcile(day)`

What are details you want to add to drive the code changes?
- Export: NDJSON + manifest (count, first/last hash, SHA-256 of the file) in the WORM bucket; download URL valid 15 min; the export itself is audited.
- Reconciliation: every card row change (from DB history/`updated_at`) has a matching audit event; every processor card has a local card and vice versa. Any mismatch → P2 alert + report.
- Migration: `REVOKE UPDATE, DELETE ON audit_events FROM app_role`; monthly partitions, detach only after 7 years.

**AC:** ☐ 32-day range → 422 ☐ Corrupted row → export marked `CHAIN_BROKEN` and alert raised ☐ `UPDATE audit_events` as app_role → permission denied ☐ Reconciliation of seeded data → 0 mismatches

### Group F: Verification and operations

### 26. PAN-leak security test suite
**Objective:** MO-5 · **Spec Kit:** T035

What prompt would you run to complete this task?
> Create a security test suite that runs all API flows with a canary PAN from the processor stub and scans logs, responses, audit rows, outbox payloads and metrics for it.

What file do you want to CREATE or UPDATE?
`tests/security/test_no_pan_leak.py`

What function do you want to CREATE or UPDATE?
`test_no_canary_pan_anywhere`, `test_error_responses_have_no_card_data`

What are details you want to add to drive the code changes?
- The stub misbehaves on purpose (returns `pan` in responses, echoes it in an error) to prove the defences work.

**AC:** ☐ 0 hits for the canary PAN or CVV across all sinks (SC-003) ☐ The suite runs in CI on every PR

### 27. Edge-case integration suite
**Objective:** All MOs · **Spec Kit:** T018, T023, T030, T041, T042, T043

What prompt would you run to complete this task?
> Implement one named integration test per row of §7 Edge Cases, using Testcontainers Postgres/Redis and the processor stub.

What file do you want to CREATE or UPDATE?
`tests/integration/test_edge_cases.py`

What function do you want to CREATE or UPDATE?
`test_ec_01_…` through `test_ec_26_…`

What are details you want to add to drive the code changes?
- The test name includes the EC ID. Each test asserts the user-visible outcome **and** the audit outcome from the table.

**AC:** ☐ 26/26 edge cases have a test and pass ☐ A CI check fails if an EC ID in this spec has no matching test

### 28. Performance and load tests
**Objective:** MO-1–MO-4 (NFR-P) · **Spec Kit:** T037

What prompt would you run to complete this task?
> Write k6 scenarios for the authorization check (500 TPS for 10 min, burst 1 500 TPS), cardholder reads/writes, issue-to-first-authorization, and freeze propagation; fail the run if any NFR-P budget is missed.

What file do you want to CREATE or UPDATE?
`tests/perf/authz_check.js`, `tests/perf/cardholder_api.js`, `tests/perf/freeze_propagation.js`

What function do you want to CREATE or UPDATE?
k6 `options.thresholds`, scenario functions

What are details you want to add to drive the code changes?
- Data set: 100 k cards, 5 M transactions. Thresholds come from §3.1 exactly. Results are stored as CI artifacts.

**AC:** ☐ All thresholds pass on the reference environment (4 vCPU × 3 pods) ☐ Freeze propagation p99 ≤ 5 s across 1 000 samples

### 29. Metrics, SLO alerts and runbooks
**Objective:** All MOs · **Spec Kit:** T038

What prompt would you run to complete this task?
> Add OpenTelemetry metrics and alert rules for every NFR-P/NFR-R target, and write runbooks for freeze propagation lag, processor outage and audit chain break.

What file do you want to CREATE or UPDATE?
`src/cards/observability/metrics.py`, `deploy/alerts.yaml`, `docs/runbooks/*.md`

What function do you want to CREATE or UPDATE?
`record_authz_decision`, `record_state_propagation_lag`

What are details you want to add to drive the code changes?
- Metric labels never include `card_id` or `customer_id` (both high-cardinality and sensitive). Only status, reason and endpoint.

**AC:** ☐ Each alert has a runbook link ☐ Chaos test: Redis killed → alert ≤ 2 min, authorization keeps working from the DB

---

## 7. Edge Cases and Failure Modes

| ID | Scenario | Expected behaviour (user-visible) | Audit / compliance implication | Task |
|---|---|---|---|---|
| EC-01 | Same issue request retried (same key, same body) | Same card returned, `Idempotent-Replayed: true` | Single `CARD_ISSUED` event | 7, 13 |
| EC-02 | Same key, different body | `409 IDEMPOTENCY_CONFLICT` | None (no effect) | 7 |
| EC-03 | Two parallel issues at 9/10 cards | One 201, one `409 CARD_LIMIT_REACHED` | One event | 13 |
| EC-04 | Processor timeout during issue | `503 PROCESSOR_UNAVAILABLE`; safe to retry with the same key | No `CARD_ISSUED`; reconciliation verifies no orphan card | 12, 13, 25 |
| EC-05 | Processor created the card but the DB commit failed | 503; compensation cancels the processor card | `ISSUE_COMPENSATED` system event | 13 |
| EC-06 | Freeze an already FROZEN card | 200 no-op | No new event | 15 |
| EC-07 | Freeze while an authorization is in flight | That auth may be approved (decided before commit); later auths declined within 5 s | Freeze event timestamp lets you prove the order | 16, 17 |
| EC-08 | Holder unfreezes an ops-frozen card or one under compliance hold | `409 CARD_UNDER_REVIEW`, "contact support" | `TRANSITION_REJECTED` logged | 4, 15 |
| EC-09 | Unfreeze with stale SCA (> 5 min) | `401 SCA_REQUIRED`, app prompts step-up | None | 9 |
| EC-10 | Two staff members update limits concurrently | One 200, other `412` with current version | Only the winning change audited | 8, 19 |
| EC-11 | Daily limit lowered below today's spend | 200, `remaining_today_minor: 0`; nothing reversed | `LIMITS_CHANGED` with before/after | 19 |
| EC-12 | Limit above ceiling / zero / negative / per_txn > daily | `422` listing every violation | None | 18 |
| EC-13 | Authorization currency ≠ card currency | DECLINE `CURRENCY_MISMATCH` | Decline stored in transactions | 17 |
| EC-14 | Repeated authorization check (same processor_ref) | Same decision; spend counted once | One transaction row | 17 |
| EC-15 | 1 000 concurrent small auths against a limit | Exactly the limit's worth approved; never over | — | 19 |
| EC-16 | Redis and DB both unavailable during auth | DECLINE `SYSTEM_UNAVAILABLE` (fail closed) | P1 alert | 16 |
| EC-17 | Cardholder reads another customer's card ID | `404 CARD_NOT_FOUND` (no existence leak) | Security log; repeated hits → alert | 9 |
| EC-18 | Support agent asks for full card details | No endpoint exists for staff; reveal → 403 | `CARD_VIEWED_BY_STAFF` for masked view only | 24 |
| EC-19 | Compliance officer approves own request | `403 SELF_APPROVAL_FORBIDDEN` | Attempt audited | 20 |
| EC-20 | Second authorization on a consumed single-use card | DECLINE `SINGLE_USE_CONSUMED` | Card already CLOSED, reason recorded | 23 |
| EC-21 | Burst of issuance or reveal requests (abuse, enumeration) | `429` with `Retry-After` | `RATE_LIMIT_HIT`; 3 reveal breaches → ops alert | 11 |
| EC-22 | Audit row tampered / chain broken | Export status `CHAIN_BROKEN`; compliance notified | P1 security incident; runbook | 25, 29 |
| EC-23 | Empty states (no cards / no transactions) | 200 with empty list and `next_cursor: null` | None | 13, 22 |
| EC-24 | Nickname containing a card number | `422 NICKNAME_INVALID` | None | 13 |
| EC-25 | Webhook REVERSED arrives before POSTED | Stored; final status REVERSED; spend decremented once | — | 21 |
| EC-26 | Operation on CLOSED or EXPIRED card | `409 INVALID_STATE_TRANSITION`; reads still work | Staff attempts audited | 4 |

---

## 8. Traceability Matrix

| Objective | Spec Kit FR / SC | Low-level tasks | Edge cases | Verification (§9) |
|---|---|---|---|---|
| MO-1 Issue | FR-001, FR-002, SC-001 | 11, 12, 13, 23 | EC-01, 03, 04, 05, 21, 24 | V-1 |
| MO-2 Freeze | FR-005, FR-006, SC-002 | 4, 10, 15, 16, 17, 23 | EC-06, 07, 08, 09, 16, 20, 26 | V-2 |
| MO-3 Limits | FR-007, FR-008 | 1, 17, 18, 19, 20 | EC-10–15 | V-3 |
| MO-4 Transactions | FR-009, SC-005 | 21, 22 | EC-23, 25 | V-4 |
| MO-5 Data protection | FR-003, FR-004, FR-014, SC-003 | 2, 3, 9, 12, 14, 26 | EC-17, 18 | V-5 |
| MO-6 Audit | FR-012, FR-013, FR-015, SC-004 | 5, 6, 10, 24, 25 | EC-22 | V-6 |
| MO-7 Safe writes | FR-010, FR-011 | 1, 5, 7, 8, 19 | EC-01, 02, 10, 14 | V-7 |
| MO-8 Ops oversight | FR-008, SC-006 | 9, 20, 24 | EC-18, 19 | V-8 |

Every one of the 29 tasks appears at least once; every EC row has a task.

---

## 9. Verification Plan

| ID | Objective | Automated tests | Data / fixtures | Reconciliation / manual review | Done when |
|---|---|---|---|---|---|
| V-1 | MO-1 | Integration: issue, caps, retries, compensation; contract (schemathesis) | `cust-001/002/003`, processor stub with latency/fault injection | Daily processor ↔ local card reconciliation = 0 diff | All EC for MO-1 green; SC-001 measured in k6 |
| V-2 | MO-2 | Unit: full state-machine table; integration: propagation; chaos: Redis/DB down | 1 000-card freeze propagation set | Runbook dry-run: freeze propagation lag | p99 ≤ 5 s over 1 000 samples |
| V-3 | MO-3 | Hypothesis property tests on limits/counters; concurrency test (1 000 auths) | Cards with tight limits, multi-currency card | Finance spot-check: 50 random declines match limits at that time | Zero over-limit approvals in property/concurrency runs |
| V-4 | MO-4 | Paging stability test; perf test on 10 k rows/card | 5 M transaction data set | — | No duplicates/gaps; p95 ≤ 200 ms |
| V-5 | MO-5 | Canary-PAN scan (Task 26); redaction unit tests; schema lint | Canary PAN `4000 0000 0000 0002` in stub | **Compliance review**: PCI scope checklist signed by security | 0 canary hits; review signed |
| V-6 | MO-6 | Audit atomicity (rollback) test; chain tamper test; grants test | Seeded 100 k events | Daily reconciliation (SC-004); **monthly compliance sample** of 25 events against source actions | 100 % of changes have events; chain verifies |
| V-7 | MO-7 | Parallel-duplicate tests; 412 race tests | — | — | Exactly-once effects in all race tests |
| V-8 | MO-8 | Full role-matrix test (§4.8); self-approval test | Staff fixtures `ops-a`, `comp-a`, `comp-b`, `support-a` | **Quarterly access review**: staff roles vs HR list | Every matrix cell tested; review recorded |

**Review checkpoints**
1. After Group A: architecture + security review (data classification, audit design).
2. After Group C: fraud/ops review of freeze semantics and reason codes.
3. Before release: compliance sign-off on V-5, V-6, V-8 evidence; performance report against §3.1.

**CI gates (every PR):** unit + integration + security + contract tests green; coverage ≥ 85 % on `domain/` and `services/`; mypy strict; ruff; perf smoke (10 % load) within 120 % of budget.
