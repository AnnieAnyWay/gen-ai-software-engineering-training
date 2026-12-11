# agents.md: AI Agent Guidelines for the Virtual Card Service

These rules apply to any AI coding agent (Claude Code, Copilot, Cursor, Codex) working on the
virtual card lifecycle service described in [`specification.md`](specification.md).
If this file conflicts with the spec, **the spec wins**. If something is still unclear, stop and
ask; don't guess. Hard rules are marked **MUST / MUST NOT**.

---

## 1. Project at a glance

- **What:** a card-management service that owns virtual card state, limits, spend counters and
  a hash-chained audit trail. A PCI-scoped vault/processor owns card numbers.
- **Who uses it:** cardholders (mobile app), support/ops/compliance staff (back office), and the
  issuer processor (real-time authorization check).
- **How to work:** take one low-level task from `specification.md` §6 at a time. Implement it,
  write its tests, tick its acceptance criteria, then stop for review.

## 2. Tech stack (assumed; do not swap without an ADR)

| Concern | Choice |
|---|---|
| Language | Python 3.12, fully type-annotated, `mypy --strict` |
| API | FastAPI, Pydantic v2 (separate request/response models per role) |
| Persistence | PostgreSQL 16 via SQLAlchemy 2 async + Alembic |
| Cache / rate limits | Redis 7 |
| HTTP client | httpx (async), timeouts always set |
| Logging / tracing | structlog JSON + OpenTelemetry |
| Tests | pytest, pytest-asyncio, Hypothesis, Testcontainers, schemathesis, k6 |
| Tooling | `uv`, ruff (lint + format), pre-commit |

New dependencies need a one-line reason in the PR and must have no known critical CVEs.

## 3. Domain rules (banking / card issuing)

1. **Card data:** the agent **MUST NOT** add any field, variable, log line, fixture, or test value
   holding a real or realistic full PAN or CVV. Use only `pan_token`, `last4`, and the canary PAN
   `4000 0000 0000 0002`, which belongs only in `tests/security/`.
2. **Money:** **MUST** use `Money` (int64 minor units + ISO 4217). **MUST NOT** use `float`,
   `Decimal` arithmetic on API boundaries, or implicit currency conversion.
3. **State changes** **MUST** go through `Card.transition()`. Never assign `card.status` directly.
4. **Every mutation** **MUST** in one DB transaction: (a) apply the change, (b) write the audit
   event via `AuditService.record`, (c) enqueue the outbox event. If any step fails, all roll back.
5. **Idempotency:** every new POST/PUT endpoint **MUST** use the `idempotent` dependency.
   A repeated request whose result is already true is a 200 no-op with no new audit event.
6. **Concurrency:** updates **MUST** use `update_with_version` (optimistic locking). No
   read-modify-write on spend counters; use the atomic conditional UPDATE.
7. **Authorization path is fail-closed:** on doubt or error → DECLINE `SYSTEM_UNAVAILABLE`.
8. **Ownership** comes from the token (`customer_id`), never from body, path or query.
   Other customers' resources → 404, not 403.
9. **Four-eyes:** high-risk actions go through `ApprovalService`; requester ≠ approver is enforced
   in code **and** by a DB constraint.
10. **Time:** UTC only, timezone-aware datetimes; never `datetime.now()` without `tz=UTC`.

## 4. Code style

- Layering: `api → services → domain`; `infra` is injected. `domain/` has no I/O imports
  (enforced by an import-linter contract).
- Naming: `snake_case` functions, `PascalCase` classes, error codes `UPPER_SNAKE`. Money fields
  end in `_minor`. Timestamps end in `_at`.
- Functions ≤ 40 lines; no bare `except:`; raise `DomainError` subclasses, never `HTTPException`,
  from services.
- Response models are allow-lists (explicit fields), never `model_dump()` of ORM objects.
- Comments explain *why*. Every non-obvious decision links to a spec section, e.g.
  `# spec §4.5: freeze exempt from If-Match`.

## 5. Testing and verification expectations

- **Definition of done** for any task: its acceptance criteria in spec §6 are all checked by a
  test or a documented manual step, CI is green, and coverage ≥ 85 % on `domain/` and `services/`.
- Write the tests in the same change as the code; for domain logic, write them first.
- Required test types by change:

| You changed… | You MUST add/update |
|---|---|
| Domain logic (state, limits, money) | Unit + Hypothesis property tests |
| An endpoint | Integration test (Testcontainers) + contract test + role-matrix rows |
| Anything that logs, errors or serialises | A case in `tests/security/test_no_pan_leak.py` |
| Anything on the authorization path | k6 threshold still passes (perf smoke) |
| A behaviour listed in spec §7 | The matching `test_ec_NN_*` test |

- Tests use fixtures from spec §5.1 (`cust-001`, `ops-a`, …). No production data, ever.
- Never weaken, skip or delete a failing test to get CI green. Report the failure instead.

## 6. Security and compliance constraints

- No secrets in code, tests or logs; read them from the settings object backed by the secrets manager.
- All outbound HTTP has a timeout; processor calls use mTLS and idempotency keys.
- Validate all input with Pydantic (strict mode); reject unknown fields (`extra="forbid"`).
- Error messages are static and safe (spec §4.7): no SQL, stack traces, hostnames or card data.
- Metrics labels **MUST NOT** contain `card_id`, `customer_id` or any PII.
- Changes to `audit_service.py`, `deps.py`, `logging.py`, migrations touching `audit_events`,
  or `processor_client.py` are **security-sensitive**: flag them in the PR summary for a
  second human reviewer.

## 7. How to treat edge cases

- The edge-case table in spec §7 is **mandatory behaviour**, not a suggestion. Before coding a
  task, list which EC rows it touches; after coding, point to the test for each one.
- When you find an edge case that isn't in the table, **don't invent behaviour silently**. Choose
  the safest option (decline, reject, no-op), add a `TODO(spec): EC-new …` note, and raise it in
  your summary so the spec can be updated.
- Safe-default priority when rules seem to conflict:
  **protect card data > keep audit integrity > fail closed on money movement > user convenience.**
- Prefer an idempotent no-op over an error for a request whose result is already true; prefer an
  error over a guess for ambiguous input.

## 8. What the agent must not do

- Must not commit, push, or change CI/deploy config unless asked.
- Must not touch the vault/processor contract (`contracts/`) without a spec change.
- Must not add endpoints, roles, states or error codes that aren't in the spec.
- Must not log request or response bodies on card endpoints.
- Must not use `print`, or `# type: ignore` without a reason comment.

## 9. Working loop for an agent

1. Read the task in spec §6, its objective (§2), related NFRs (§3) and EC rows (§7).
2. State a short plan: files, functions, tests.
3. Implement the code and tests, then run `uv run pytest -m "unit or integration or security"`
   plus `ruff` and `mypy`.
4. Report: acceptance criteria ticked, EC tests added, any `TODO(spec)` items, and any
   security-sensitive files touched.
