# Specification Analysis Report (/speckit-analyze, 2026-12-11)

| ID | Category | Severity | Location | Summary | Resolution |
|---|---|---|---|---|---|
| A1 | Coverage gap | HIGH | FR-011 | No task implements optimistic locking (`version` / `If-Match` → 412) | Added T039 |
| A2 | Coverage gap | MEDIUM | FR-015 | 7-year retention + no-delete grants have no task | Added T040 |
| A3 | Coverage gap | MEDIUM | FR-008 | Approval flow covered for hold lift, not for limit raise above ceiling | T033 scope extended |
| A4 | Coverage gap | LOW | SC-001 | No measurement for issue-to-use < 30 s | Covered by T037 scenario |
| A5 | Constitution | OK | I–VII | No principle violations found | — |
| A6 | Ambiguity | OK | spec.md | 0 NEEDS CLARIFICATION remaining | — |

## Coverage summary (after fixes)

| Requirement | Tasks |
|---|---|
| FR-001 | T015, T016 |
| FR-002 | T015, T018 |
| FR-003 | T006, T035 |
| FR-004 | T017 |
| FR-005 | T007 |
| FR-006 | T021, T022, T023 |
| FR-007 | T024–T027 |
| FR-008 | T033 |
| FR-009 | T029, T030 |
| FR-010 | T010 |
| FR-011 | T039 |
| FR-012 | T009, T036 |
| FR-013 | T034 |
| FR-014 | T005 |
| FR-015 | T040 |

Requirements: 15 · Tasks: 40 · Coverage: 100 % · Critical issues: 0

---

# Re-run: `/speckit-analyze` in a fresh Claude Code session (2026-12-11, 16:29)

An independent run (screenshot `docs/screenshots/02-speckit-analyze.png`) was stricter than the
first pass. It reported **3 CRITICAL constitution findings**, plus high-severity gaps in
data-model field coverage and task ordering. Only C1 is visible in full in the screenshot.
Rows marked † are from a follow-up review done by hand against the categories the report names,
not a copy of the report's own text.

| ID | Finding | Fix in tasks.md |
|---|---|---|
| C1 | Principle VI: spec edge cases are mandatory tests, but only T018/T023/T030 test any (missing: closed/expired ops, issuance burst, staff reveal, broken chain, currency mismatch, single-use 2nd auth, concurrent staff updates) | Added **T041** edge-case suite (one test per edge case, CI-enforced) |
| C2† | Principle VI: US5 and US6 have no test tasks | Added **T042** (close) and **T043** (ops/compliance) |
| C3† | Principle V: role matrix / SCA / ownership not verified by any task | Added **T045** security matrix tests; **T044** state-machine table tests |
| H1† | Ordering: T039 (optimistic locking) and T040 (retention) sat after Polish though US2/US3 depend on them | Moved into Phase 2, after T008 |
| H2† | Data-model constrained fields lacked task citations (Card.type/nickname/currency, CardLimits.*, SpendCounter, Transaction.processor_ref, ApprovalRequest constraint) | Citations added to T015, T025, T028, T033, T039 |

Tasks: 45 · Requirements coverage: 100 % · Open critical issues: 0.
The graded `specification.md` already covered these in Tasks 4, 9, 23, 24 and 27 (26/26 edge cases);
the gap was in the Spec Kit `tasks.md` draft only.
