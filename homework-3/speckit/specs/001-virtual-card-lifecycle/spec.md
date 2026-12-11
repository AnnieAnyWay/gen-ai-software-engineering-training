# Feature Specification: Virtual Card Lifecycle

**Feature Branch**: `homework-3-submission`

**Created**: 2026-12-11

**Status**: Draft

**Input**: User description: "Virtual card lifecycle for a regulated issuer: cardholders issue
virtual cards (single-use or multi-use), freeze/unfreeze, set spending limits, view transactions,
and close cards. Internal ops/compliance can look up cards (masked), apply compliance freezes with
reason codes, review limit changes with four-eyes approval, and export an audit trail. Out of
scope: physical cards, KYC onboarding, settlement, disputes."

## Clarifications

### Session 2026-12-11

- Q: Card cap per customer, and do single-use cards count? → A: 10 multi-use; single-use cards
  are excluded and capped separately at 5 unused.
- Q: Audit retention period? → A: 7 years, non-deletable.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Issue a virtual card (Priority: P1)

A verified cardholder creates a virtual card linked to their account, choosing multi-use or
single-use, an optional nickname, and optional limits. The card is usable immediately.

**Why this priority**: No other story has value without a card.

**Independent Test**: Issue a card for a fixture customer; it appears in their card list as
`ACTIVE` with `last4` and expiry, and an `CARD_ISSUED` audit event exists.

**Acceptance Scenarios**:

1. **Given** a verified customer with fewer than 10 multi-use cards, **When** they issue a card,
   **Then** the card is `ACTIVE`, only `last4`/expiry are shown, and one audit event is recorded.
2. **Given** the same request is retried with the same idempotency key, **When** it is received,
   **Then** the same card is returned and no second card exists.
3. **Given** a customer already holding 10 multi-use cards, **When** they issue another,
   **Then** the request is rejected with `CARD_LIMIT_REACHED` and nothing is created.

---

### User Story 2 - Freeze and unfreeze a card (Priority: P1)

A cardholder who suspects misuse freezes a card instantly; new authorizations are declined.
They can unfreeze it later after strong authentication, unless compliance froze it.

**Why this priority**: Freeze is the primary safety control and reduces fraud loss.

**Independent Test**: Freeze a card, send a test authorization, see it declined with reason
`CARD_FROZEN`; unfreeze with SCA and see the next authorization approved.

**Acceptance Scenarios**:

1. **Given** an `ACTIVE` card, **When** the owner freezes it, **Then** status becomes `FROZEN`
   and authorizations are declined within 5 s.
2. **Given** a card frozen by the owner, **When** the owner unfreezes with fresh SCA,
   **Then** status becomes `ACTIVE`.
3. **Given** a card under `COMPLIANCE_HOLD`, **When** the owner tries to unfreeze, **Then** it is
   rejected with `CARD_UNDER_REVIEW` and the attempt is audited.
4. **Given** a card already `FROZEN`, **When** the owner freezes again, **Then** the call succeeds
   as a no-op and no duplicate audit event is created.

---

### User Story 3 - Set spending limits (Priority: P2)

A cardholder sets per-transaction, daily, and monthly limits and can block merchant categories.
Authorizations that exceed a limit are declined with a clear reason.

**Why this priority**: Core budget/fraud control, but cards work without custom limits.

**Independent Test**: Set a daily limit of 50.00; two test authorizations of 30.00 — first
approved, second declined `LIMIT_EXCEEDED_DAILY`.

**Acceptance Scenarios**:

1. **Given** an active card, **When** the owner sets limits within the product ceiling,
   **Then** they apply to the next authorization.
2. **Given** a limit above the product ceiling, **When** submitted, **Then** it is rejected with
   `LIMIT_ABOVE_CEILING` and the owner is told the ceiling.
3. **Given** spend today is 80.00, **When** the owner lowers the daily limit to 50.00,
   **Then** the limit is accepted, remaining today is 0.00, and no past transaction is reversed.

---

### User Story 4 - View card transactions (Priority: P2)

A cardholder sees a paginated list of authorizations and their status (pending, posted,
declined, reversed) with merchant name, amount, and decline reason.

**Why this priority**: Needed to notice fraud and trust the product.

**Independent Test**: Seed 250 transactions; fetch pages of 50 newest-first, with no duplicates
or gaps while new transactions arrive.

**Acceptance Scenarios**:

1. **Given** a card with no transactions, **When** listed, **Then** an empty list with an
   explanatory empty state is returned (not an error).
2. **Given** new transactions arrive during paging, **When** the next page is fetched,
   **Then** no item is repeated or skipped.

---

### User Story 5 - Close a card (Priority: P3)

A cardholder permanently closes a card. Closed cards cannot be reopened; pending authorizations
still settle.

**Acceptance Scenarios**:

1. **Given** an active or frozen card, **When** the owner closes it with SCA, **Then** it is
   `CLOSED`, all new authorizations are declined, and history remains visible.
2. **Given** a single-use card after its first approved authorization, **Then** the system closes
   it automatically.

---

### User Story 6 - Ops/compliance oversight (Priority: P2)

Support and ops staff look up a customer's cards with masked data; compliance officers place
and lift compliance holds with reason codes; limit raises above policy go through four-eyes
approval; compliance exports the audit trail for a date range.

**Why this priority**: Required for regulated operation; blocks launch, not MVP demo.

**Independent Test**: An ops analyst requests a hold lift; the same user cannot approve it;
a second compliance officer approves; both actions are in the audit export.

**Acceptance Scenarios**:

1. **Given** a support agent, **When** they view a card, **Then** they see `last4` only, and the
   view itself is audited.
2. **Given** a compliance hold lift requested by user A, **When** user A tries to approve it,
   **Then** it is rejected with `SELF_APPROVAL_FORBIDDEN`.
3. **Given** a date range of 31 days or less, **When** compliance exports the audit trail,
   **Then** they receive a file whose hash chain verifies end-to-end.

### Edge Cases

- Duplicate/retried requests (same idempotency key, same or different body).
- Freeze racing an in-flight authorization.
- Two staff members changing the same card at once (stale version).
- Lowering a limit below what has already been spent in the period.
- Unfreeze attempt on a card under compliance hold.
- Operations on a `CLOSED` or expired card.
- Card processor timeout or partial failure during issue/freeze.
- Burst of card creation from one customer (abuse/enumeration).
- Support agent trying to view full card details.
- Audit export across a broken hash chain.
- Currency mismatch between limit and authorization.
- Single-use card receiving a second authorization.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST let a verified cardholder issue a multi-use or single-use virtual card.
- **FR-002**: System MUST cap a customer at 10 non-closed multi-use cards and, separately,
  5 unused single-use cards.
- **FR-003**: System MUST never store, log, or return full PAN/CVV; only `last4` and expiry.
- **FR-004**: System MUST let the owner reveal full card details via a short-lived single-use
  token issued after fresh SCA.
- **FR-005**: System MUST support states `ACTIVE`, `FROZEN`, `COMPLIANCE_HOLD`, `CLOSED`,
  `EXPIRED` with only defined transitions allowed.
- **FR-006**: System MUST make a freeze effective for authorizations within 5 s and decline
  when card state cannot be determined.
- **FR-007**: Cardholders MUST be able to set per-transaction, daily, and monthly limits and
  merchant category blocks, within a product ceiling.
- **FR-008**: Limit raises above the product ceiling MUST require ops request + compliance
  approval by a different person.
- **FR-009**: System MUST provide a paginated, newest-first transaction list per card.
- **FR-010**: Every mutating request MUST be idempotent via a client-supplied key.
- **FR-011**: Concurrent updates MUST be detected and rejected, not silently overwritten.
- **FR-012**: Every state/limit change and every staff view of card data MUST produce an
  immutable audit event in the same transaction as the change.
- **FR-013**: Compliance MUST be able to export audit events for a date range with a
  verifiable hash chain.
- **FR-014**: Errors MUST use stable machine-readable codes and never include card data.
- **FR-015**: Audit events MUST be retained for 7 years and be non-deletable through any API.

### Key Entities

- **Card**: card_id, customer_id, type (multi/single-use), status, last4, expiry, nickname,
  pan_token (vault reference), version, timestamps.
- **CardLimits**: per-card limits in minor units + currency, blocked MCC list, version.
- **SpendCounter**: rolling daily/monthly spent amounts per card.
- **Transaction**: authorization view: amount, currency, merchant, MCC, status, decline reason.
- **AuditEvent**: append-only record with actor, role, action, masked before/after, reason,
  hash chain.
- **ApprovalRequest**: four-eyes request: requester, approver, action, status, expiry.
- **IdempotencyRecord**: key, request hash, stored response, expiry.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A cardholder can issue and start using a card in under 30 seconds end-to-end.
- **SC-002**: 99 % of freezes take effect for authorizations within 5 seconds.
- **SC-003**: 0 occurrences of full PAN/CVV in logs, errors, or analytics (automated scan).
- **SC-004**: 100 % of state/limit changes have a matching audit event (daily reconciliation).
- **SC-005**: Transaction list pages load in under 1 second for 95 % of requests.
- **SC-006**: No high-risk ops action completes without two distinct approvers.

## Assumptions

- Customer identity, KYC, and authentication (including SCA) exist and are reused.
- A PCI-compliant issuer processor and vault provide PAN generation, tokenization, and
  authorization decisions call our limit/state check.
- Single currency per card; FX out of scope.
- Notifications (push/email) are handled by an existing service and only triggered here.
