# Quickstart: verifying the feature (hypothetical implementation)

1. `docker compose up postgres redis processor-stub`
2. `alembic upgrade head && uvicorn cards.api.app:app`
3. Issue a card as fixture customer `cust-001` → expect 201, `last4` only.
4. Freeze → call `/internal/v1/authorizations/check` → expect `DECLINE CARD_FROZEN` within 5 s.
5. Set daily limit 5000 minor units → two checks of 3000 → APPROVE, DECLINE LIMIT_EXCEEDED_DAILY.
6. `pytest -m "unit or integration or security"`; `k6 run tests/perf/authz_check.js`.
7. Run `jobs/reconciliation.py --date today` → expect 0 unmatched state changes vs audit events.
