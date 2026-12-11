# Virtual Card Lifecycle Constitution

## Core Principles

### I. Cardholder Data Minimization (NON-NEGOTIABLE)
- The full PAN and CVV MUST never be stored, logged, traced, cached, or returned by the
  card-management service. They live only in the PCI-scoped vault / issuer processor.
- The service handles cards by opaque `card_id` (UUIDv7) and a `pan_token` from the vault.
  The only PAN fragment allowed outside the vault is `last4`.
- Full card details are revealed to the card owner only by a short-lived, single-use
  reveal token that the client exchanges directly with the vault (the service never proxies it).
- Logs, error messages, metrics labels, and analytics events MUST pass a redaction filter
  that is covered by automated tests.

Rationale: keeps the service out of PCI DSS CDE scope, so a leak can't expose card data.

### II. Exact Money
- Amounts are integer minor units (`amount_minor: int64`) plus ISO 4217 `currency`.
  Floating point MUST NOT be used for money anywhere: code, DB, JSON.
- Limits and spend accumulate in the card's currency; FX conversion is out of scope.
- Rounding, if ever needed, is banker's rounding and documented at the call site.

Rationale: no float drift; reconciliation must match to the minor unit.

### III. Idempotent, Concurrency-Safe Writes
- Every mutating endpoint requires an `Idempotency-Key` header. Same key + same body within
  24 h returns the original result; same key + different body returns `409 IDEMPOTENCY_CONFLICT`.
- Card rows carry a `version`; updates use optimistic locking (`If-Match`), returning
  `412 PRECONDITION_FAILED` on mismatch. No last-write-wins on state or limits.
- State changes follow the card state machine only; illegal transitions return
  `409 INVALID_STATE_TRANSITION` and change nothing.

Rationale: mobile retries and concurrent ops actions are normal, not exceptional.

### IV. Immutable Audit Trail
- Every state, limit, or access-sensitive action writes an audit event **in the same DB
  transaction** as the change (transactional outbox). No change without its audit row.
- Audit events are append-only, hash-chained (`prev_hash`), and hold actor, role, action,
  before/after (masked), reason code, request id, idempotency key, and UTC timestamp.
- Ops reads of a customer's card data are themselves audited.
- Retention: 7 years (assumed policy); deletion is not offered by any API.

Rationale: SOC 2 / PCI DSS req. 10 and regulator inquiries need provable history.

### V. Least Privilege & Separation of Duties
- Roles: `cardholder`, `support_agent`, `ops_analyst`, `compliance_officer`, `system`.
  Each endpoint declares the allowed roles; default is deny.
- Cardholders act only on their own cards (ownership checked server-side, never from the client).
- High-risk ops actions (compliance freeze lift, limit raise above policy ceiling) require
  four-eyes approval: requester ≠ approver.
- Sensitive cardholder actions (reveal details, unfreeze, raise limit) require recent
  strong customer authentication (SCA ≤ 5 min old).

Rationale: PSD2 SCA and internal-fraud controls.

### VI. Verification-First
- Every mid-level objective has named verification: automated tests plus, where relevant,
  a reconciliation or compliance review step.
- Tests are written alongside or before implementation; a task is done only when its
  acceptance criteria are checked by a test or a documented review.
- Edge cases listed in the spec are mandatory test cases, not suggestions.

### VII. Measured Performance & Reliability
- Performance targets are explicit percentiles with stated assumptions; changes that
  regress a budget block release.
- Freeze is a safety control: it MUST propagate to authorization within 5 s (p99) and must
  fail closed: if the state is unknown, authorization is declined.

## Regulatory & Security Constraints

- Frameworks considered: PCI DSS v4.0, PSD2 SCA, GDPR (data minimisation, purpose limitation),
  SOC 2 (audit, change management).
- TLS 1.2+ in transit; encryption at rest for all stores; secrets from a secrets manager only.
- PII (name, email) is never placed in logs; user references use internal `customer_id`.
- Rate limits protect issuance and reveal endpoints from abuse and enumeration.

## Development Workflow & Quality Gates

- Spec → plan → tasks → implementation; every task traces to a mid-level objective ID.
- Gates per PR: unit + integration tests green, redaction tests green, coverage ≥ 85 % on
  domain code, audit-event contract tests green, performance smoke within budget.
- Any change touching cardholder data, audit, or authorization needs a second reviewer.

## Governance

This constitution supersedes other project practices. Amendments require a written rationale,
reviewer approval, and a version bump (MAJOR: principle removed/redefined; MINOR: principle
added/expanded; PATCH: wording). Every spec, plan, and PR review checks compliance with it.
`agents.md` and the editor rules restate these principles for AI agents.

**Version**: 1.0.0 | **Ratified**: 2026-12-11 | **Last Amended**: 2026-12-11
