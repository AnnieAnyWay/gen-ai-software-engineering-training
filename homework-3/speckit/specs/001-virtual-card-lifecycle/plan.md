# Implementation Plan: Virtual Card Lifecycle

**Branch**: `homework-3-submission` | **Date**: 2026-12-11 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-virtual-card-lifecycle/spec.md`

## Summary

A card-management service that owns virtual card state, limits, and audit for a regulated
issuer. Card numbers never enter the service: a PCI-scoped vault/issuer processor creates and
holds the PAN, and calls our authorization-check endpoint in real time. We keep `card_id`,
`pan_token`, `last4`, state, limits, spend counters, and a hash-chained audit log. Writes are
idempotent and use optimistic locking. A Redis card-state cache gives the low-latency read the
authorization check needs. It fails closed, and the transactional outbox invalidates it.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2 (async) + Alembic, httpx (processor
client), structlog (with redaction processor), OpenTelemetry

**Storage**: PostgreSQL 16 (system of record, audit, outbox, idempotency); Redis 7 (card-state
cache for authorization path, rate-limit counters)

**Testing**: pytest, pytest-asyncio, Hypothesis (property tests for limits/state machine),
Testcontainers (Postgres/Redis), schemathesis (contract), k6 (load)

**Target Platform**: Linux containers on Kubernetes

**Project Type**: web-service (REST API; cardholder + ops/compliance surfaces)

**Performance Goals** (assumed targets, see research.md R-6):
- Authorization check: p99 ≤ 50 ms server time at 500 TPS sustained, 1 500 TPS burst
- Cardholder reads: p95 ≤ 200 ms, p99 ≤ 400 ms
- Cardholder writes (issue/freeze/limits): p95 ≤ 500 ms, p99 ≤ 1 s (issue includes processor call: p95 ≤ 1.5 s)
- Freeze → authorization decline propagation: p99 ≤ 5 s
- Audit export: 31-day range, ≤ 1 M events, completes ≤ 60 s (async job)

**Constraints**: no PAN/CVV in service; money as int64 minor units; fail-closed authorization;
availability 99.95 % monthly for auth-check, 99.9 % for other endpoints; RPO 0 / RTO 15 min

**Scale/Scope**: 2 M customers, 5 M cards, 20 M transactions/month (assumed)

## Constitution Check

| Principle | Gate | Status |
|---|---|---|
| I. Data minimization | No PAN/CVV fields in any model, log, or contract; reveal via vault token | PASS |
| II. Exact money | All amounts `amount_minor` + `currency`; no float columns | PASS |
| III. Idempotency/concurrency | Idempotency-Key on all POST/PATCH; `version` + If-Match | PASS |
| IV. Audit | Audit + outbox written in same TX; hash chain; 7-year retention | PASS |
| V. Least privilege | Role matrix per endpoint; four-eyes ApprovalRequest; SCA freshness | PASS |
| VI. Verification-first | Every FR mapped to tests in tasks.md | PASS (verified post-tasks) |
| VII. Performance | Budgets above; load tests in CI | PASS |

Post-design re-check: PASS. No violations, so no Complexity Tracking needed.

## Project Structure

### Documentation (this feature)

```text
specs/001-virtual-card-lifecycle/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/openapi-outline.md
└── tasks.md
```

### Source Code (hypothetical, at implementation repo root)

```text
src/cards/
├── domain/        # money.py, card.py (state machine), limits.py, errors.py
├── api/           # cardholder.py, ops.py, authz_check.py, deps.py (auth, roles, SCA)
├── services/      # card_service.py, limit_service.py, approval_service.py, audit_service.py
├── infra/         # db.py, repositories.py, outbox.py, processor_client.py, cache.py, idempotency.py
├── observability/ # logging.py (redaction), metrics.py
└── jobs/          # outbox_relay.py, audit_export.py, reconciliation.py, single_use_expiry.py
migrations/
tests/
├── unit/ integration/ contract/ security/ perf/
```

**Structure Decision**: single service, layered domain/services/api/infra, so domain rules are
testable without I/O.
