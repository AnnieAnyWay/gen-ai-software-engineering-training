# API Contract Outline (v1)

All mutating calls require `Idempotency-Key`; updates to existing cards require `If-Match: <version>`.
Errors: `{"error": {"code": "STABLE_CODE", "message": "...", "request_id": "..."}}`, never with card data.

## Cardholder (role: cardholder, own cards only)
| Method | Path | Notes | Success | Errors |
|---|---|---|---|---|
| POST | /v1/cards | issue (type, nickname, currency, limits?) | 201 | 409 CARD_LIMIT_REACHED, 429, 502 PROCESSOR_UNAVAILABLE |
| GET | /v1/cards | list own cards, cursor paging | 200 | |
| GET | /v1/cards/{id} | masked card | 200 | 404 CARD_NOT_FOUND |
| POST | /v1/cards/{id}/freeze | | 200 | 409 INVALID_STATE_TRANSITION, 412 |
| POST | /v1/cards/{id}/unfreeze | SCA ≤ 5 min | 200 | 401 SCA_REQUIRED, 409 CARD_UNDER_REVIEW |
| PUT | /v1/cards/{id}/limits | | 200 | 422 LIMIT_INVALID, 422 LIMIT_ABOVE_CEILING, 412 |
| GET | /v1/cards/{id}/transactions | cursor, limit ≤ 100 | 200 | 400 INVALID_CURSOR |
| POST | /v1/cards/{id}/reveal-token | SCA; returns vault token TTL 60 s | 201 | 401 SCA_REQUIRED, 429 |
| POST | /v1/cards/{id}/close | SCA | 200 | 409 CARD_UNDER_REVIEW |

## Ops / compliance
| Method | Path | Roles |
|---|---|---|
| GET | /v1/ops/customers/{cid}/cards | support_agent, ops_analyst, compliance_officer (view audited) |
| POST | /v1/ops/cards/{id}/freeze | ops_analyst, compliance_officer (reason_code required) |
| POST | /v1/ops/cards/{id}/compliance-hold | compliance_officer |
| POST | /v1/ops/approvals | ops_analyst, compliance_officer (create request) |
| POST | /v1/ops/approvals/{id}/decision | compliance_officer ≠ requester |
| POST | /v1/ops/audit-exports | compliance_officer; async job, range ≤ 31 days |
| GET | /v1/ops/audit-exports/{job_id} | compliance_officer |

## Internal (role: system, mTLS from processor)
| POST | /internal/v1/authorizations/check | returns APPROVE / DECLINE + reason; p99 ≤ 50 ms |
| POST | /internal/v1/processor-events | webhook: txn posted/reversed; signature verified |
