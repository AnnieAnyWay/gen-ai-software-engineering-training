---
description: Project rules for Claude Code in the virtual card service (FinTech defaults)
paths:
  - "src/**"
  - "tests/**"
  - "migrations/**"
---

# Claude Code rules: virtual card service

Read `agents.md` and `specification.md` before changing code. These rules are short reminders
of the defaults Claude must apply on every edit.

## Always
- Use `Money` (int64 `*_minor` + ISO 4217) for amounts. Name money fields `*_minor`.
- Change card status only via `Card.transition()`; write the audit event + outbox in the same DB TX.
- Add `Depends(idempotent)` to every new POST/PUT; use `update_with_version` for updates.
- Declare roles with `require_roles(...)` on every route; resolve ownership from the token.
- Use timezone-aware UTC datetimes and UUIDv7 IDs.
- Set explicit timeouts on every outbound call.
- Pair each change with tests: unit/property for domain, integration + contract for endpoints,
  `test_ec_NN_*` for spec §7 edge cases.
- Reference the spec section in comments for non-obvious choices (`# spec §4.4`).

## Never
- Never write a realistic PAN/CVV anywhere (code, fixtures, docs, commit messages). The canary PAN
  is allowed only in `tests/security/`.
- Never log request/response bodies of card endpoints, `pan_token`, reveal tokens or JWTs.
- Never use `float` for money, or `datetime.now()` / `utcnow()` without `tz=UTC`.
- Never return ORM objects directly. Use explicit per-role response models.
- Never return 403 for another customer's card (use 404).
- Never catch-and-ignore exceptions on the authorization path; fail closed.
- Never add new states, roles, error codes or endpoints that are not in the spec.
- Never skip or delete failing tests, and never commit or push unless asked.

## Naming
- Error codes `UPPER_SNAKE`, matching spec §4.7. Audit actions are verbs in past tense (`CARD_FROZEN`).
- Tests: `test_<unit>_<behaviour>`; edge cases: `test_ec_07_freeze_during_inflight_auth`.

## When unsure
Choose the safest behaviour (decline / reject / no-op), leave `TODO(spec): …`, and say so in
your summary.

## Before finishing a task
Run `uv run ruff check . && uv run mypy src && uv run pytest -m "unit or integration or security"`,
then list the acceptance criteria you met and any security-sensitive files you touched.
