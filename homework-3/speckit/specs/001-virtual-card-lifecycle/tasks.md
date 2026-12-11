# Tasks: Virtual Card Lifecycle

**Input**: Design documents from `specs/001-virtual-card-lifecycle/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

Format: `[ID] [P?] [Story] Description` with file path. [P] = parallelizable.

## Phase 1: Setup

- [ ] T001 Create project skeleton per plan.md structure in `src/cards/`, `tests/`, `migrations/`
- [ ] T002 [P] Configure ruff, mypy --strict, pytest markers (unit/integration/contract/security/perf) in `pyproject.toml`
- [ ] T003 [P] Add docker-compose with Postgres 16, Redis 7, processor stub in `docker-compose.yml`

## Phase 2: Foundational (blocks all stories)

- [ ] T004 [P] Money value object (int64 minor units + ISO 4217, no float) in `src/cards/domain/money.py` (data-model.md CardLimits.*_minor)
- [ ] T005 [P] Error catalogue + error envelope in `src/cards/domain/errors.py` (contracts/openapi-outline.md)
- [ ] T006 [P] Redacting structured logger in `src/cards/observability/logging.py` (FR-003)
- [ ] T007 Card state machine in `src/cards/domain/card.py` (data-model.md Card.status, state machine table)
- [ ] T008 DB schema + migrations: cards, card_limits, spend_counters, transactions, audit_events, approvals, idempotency, outbox in `migrations/versions/0001_init.py` (data-model.md all entities)
- [ ] T009 Audit service with hash chain, same-TX write in `src/cards/services/audit_service.py` (FR-012, data-model.md AuditEvent.hash)
- [ ] T010 Idempotency middleware in `src/cards/infra/idempotency.py` (FR-010, data-model.md IdempotencyRecord)
- [ ] T011 AuthN/role/ownership/SCA dependencies in `src/cards/api/deps.py` (constitution V)
- [ ] T012 Transactional outbox + relay job in `src/cards/infra/outbox.py`, `src/cards/jobs/outbox_relay.py`
- [ ] T013 [P] Rate limiter (Redis token bucket) in `src/cards/infra/rate_limit.py`
- [ ] T039 Optimistic locking: `version` column, `If-Match` → 412 PRECONDITION_FAILED in `src/cards/infra/repositories.py` (FR-011, data-model.md Card.version, CardLimits.version); depends on T008
- [ ] T040 [P] Audit retention: revoke UPDATE/DELETE grants, 7-year partition policy in `migrations/versions/0002_audit_retention.py` (FR-015, data-model.md AuditEvent); depends on T008
- [ ] T044 [P] Unit tests: full state-machine table (state × action × role) in `tests/unit/test_card_state_machine.py` (data-model.md Card.status, Card.frozen_by)
- [ ] T045 [P] Security tests: role matrix + ownership 404 + SCA freshness in `tests/security/test_authz_matrix.py` (constitution V)

## Phase 3: US1 Issue a card (P1) 🎯 MVP

- [ ] T014 [P] [US1] Processor client (issue, timeout 2 s, retries with same idempotency key) in `src/cards/infra/processor_client.py`
- [ ] T015 [US1] `CardService.issue_card` incl. caps (FR-002; data-model.md Card.type, Card.status, Card.nickname, Card.currency) in `src/cards/services/card_service.py`
- [ ] T016 [US1] `POST /v1/cards`, `GET /v1/cards`, `GET /v1/cards/{id}` in `src/cards/api/cardholder.py`
- [ ] T017 [P] [US1] Reveal token endpoint (FR-004) in `src/cards/api/cardholder.py`
- [ ] T018 [P] [US1] Tests: issue happy path, retry, cap, processor timeout in `tests/integration/test_issue_card.py`

## Phase 4: US2 Freeze/unfreeze (P1)

- [ ] T019 [US2] `CardService.freeze/unfreeze` with frozen_by rules in `src/cards/services/card_service.py`
- [ ] T020 [US2] Freeze/unfreeze endpoints in `src/cards/api/cardholder.py`
- [ ] T021 [US2] Card-state cache + fail-closed read in `src/cards/infra/cache.py` (research R-5)
- [ ] T022 [US2] Authorization check endpoint in `src/cards/api/authz_check.py` (FR-006)
- [ ] T023 [P] [US2] Tests: propagation ≤ 5 s, idempotent re-freeze, compliance-hold block in `tests/integration/test_freeze.py`

## Phase 5: US3 Limits (P2)

- [ ] T024 [US3] Limit validation (per_txn ≤ daily ≤ monthly ≤ ceiling, MCC format) in `src/cards/domain/limits.py`
- [ ] T025 [US3] `LimitService.set_limits` + atomic spend counter in `src/cards/services/limit_service.py` (data-model.md CardLimits.per_txn_minor/daily_minor/monthly_minor/blocked_mcc, SpendCounter.spent_minor)
- [ ] T026 [US3] Limit evaluation inside authorization check in `src/cards/api/authz_check.py`
- [ ] T027 [P] [US3] Property tests (Hypothesis) for limits and counters in `tests/unit/test_limits.py`

## Phase 6: US4 Transactions (P2)

- [ ] T028 [US4] Processor webhook ingest with signature check + dedupe by processor_ref (data-model.md Transaction.processor_ref, Transaction.status) in `src/cards/api/processor_events.py`
- [ ] T029 [US4] Cursor-paginated transaction list in `src/cards/api/cardholder.py` (research R-8)
- [ ] T030 [P] [US4] Tests: empty state, paging stability under inserts in `tests/integration/test_transactions.py`

## Phase 7: US5 Close (P3)

- [ ] T031 [US5] Close + single-use auto-close in `src/cards/services/card_service.py` (research R-7)
- [ ] T042 [P] [US5] Tests: close declines new auths, history readable, single-use 2nd auth declined, holder cannot close under hold in `tests/integration/test_close.py`

## Phase 8: US6 Ops/compliance (P2)

- [ ] T032 [US6] Ops lookup (masked, audited views) in `src/cards/api/ops.py`
- [ ] T033 [US6] Compliance hold + ApprovalService four-eyes (hold lift AND limit raise above ceiling, FR-008; data-model.md ApprovalRequest.approved_by ≠ requested_by, expires_at) in `src/cards/services/approval_service.py`
- [ ] T034 [US6] Audit export job with chain verification in `src/cards/jobs/audit_export.py` (FR-013)
- [ ] T043 [P] [US6] Tests: masked staff view audited, support cannot place hold, self-approval 403, expired/stale approval, broken-chain export in `tests/integration/test_ops.py`

## Phase 9: Polish & cross-cutting

- [ ] T035 [P] PAN-leak security scan tests (logs, errors, responses) in `tests/security/test_no_pan_leak.py` (SC-003)
- [ ] T036 [P] Daily audit reconciliation job in `src/cards/jobs/reconciliation.py` (SC-004)
- [ ] T037 [P] k6 load tests for authz check, reads, and issue-to-first-auth (SC-001) in `tests/perf/` (plan performance goals)
- [ ] T038 [P] Metrics + SLO alerts in `src/cards/observability/metrics.py`
- [ ] T041 Edge-case suite: one named test per spec edge case (closed/expired ops, issuance burst, staff reveal attempt, broken chain export, currency mismatch, single-use 2nd auth, concurrent staff updates, …) in `tests/integration/test_edge_cases.py` (constitution VI); CI fails if an edge case has no test


## Dependencies

Setup → Foundational (T039/T040 right after T008; T044/T045 alongside T007/T011) → US1 → (US2, US3, US4 in parallel) → US5, US6 → Polish.
US2/US3 both touch `authz_check.py`: run T022 before T026.

## Parallel example (US1)

T014, T017, T018 in parallel after T015's interface is agreed.

## Implementation strategy

Tests are written with or before each story's implementation (constitution VI). MVP = Phases 1–4 (issue + freeze). Then limits, transactions, ops, close, polish.
