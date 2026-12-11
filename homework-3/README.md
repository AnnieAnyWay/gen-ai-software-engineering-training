# 💳 Homework 3: Specification-Driven Design: Virtual Card Lifecycle

> **Student Name**: Anna Palashevska
> **Date Submitted**: 2026-12-11
> **AI Tools Used**: Claude Code (Claude Opus 5.5), GitHub Spec Kit 1.4.6 (`specify` CLI + `/speckit-*` skills)

---

## 📋 Task summary

This homework is a **specification package, with no code**, for a virtual card lifecycle feature at a
regulated card issuer:

- Cardholders issue cards (multi-use or single-use), freeze and unfreeze them, set limits, view transactions and close cards.
- Support, ops and compliance staff work with masked data, use four-eyes approvals and export an audit trail.

| File | What it is |
|---|---|
| [`specification.md`](specification.md) | **Main deliverable.** A layered spec: high-level objective → 8 mid-level objectives → non-functional targets → implementation notes → beginning/ending context → 29 low-level tasks in the course template format, each with acceptance criteria. Also has 26 edge cases, a traceability matrix and a verification plan |
| [`agents.md`](agents.md) | Guidelines for AI agents: tech stack, banking rules, code style, testing, security, how to handle edge cases |
| [`.claude/rules/fintech-card-service.md`](.claude/rules/fintech-card-service.md) + [`CLAUDE.md`](CLAUDE.md) | Editor/AI rules for Claude Code, loaded automatically for `src/`, `tests/` and `migrations/` |
| [`speckit/`](speckit/) | Spec Kit working files: [constitution](speckit/.specify/memory/constitution.md), [spec](speckit/specs/001-virtual-card-lifecycle/spec.md), [plan](speckit/specs/001-virtual-card-lifecycle/plan.md), [research](speckit/specs/001-virtual-card-lifecycle/research.md), [data model](speckit/specs/001-virtual-card-lifecycle/data-model.md), [API outline](speckit/specs/001-virtual-card-lifecycle/contracts/openapi-outline.md), [tasks](speckit/specs/001-virtual-card-lifecycle/tasks.md), [analysis report](speckit/specs/001-virtual-card-lifecycle/analysis.md) |
| [`HOWTORUN.md`](HOWTORUN.md) | How to read and check the package |

---

## 🧭 Rationale

### Why a hybrid of Spec Kit and the course template
GitHub Spec Kit gives a disciplined pipeline:

1. **constitution:** rules that can't be broken
2. **specify:** user stories and FR/SC requirements
3. **clarify:** forced answers to open questions
4. **plan:** technical design
5. **tasks:** the task breakdown
6. **analyze:** a cross-check of all of the above

But its output is split across many files, and its spec stage leaves out technology on purpose. The
course expects one layered `specification.md` where each task has a prompt, file and function. So I used
Spec Kit as the **drafting engine** and wrote the final spec in the course format. Every objective and task
links back to Spec Kit IDs (`FR-xxx`, `SC-xxx`, `T0xx`), so you can follow the path from both directions.

What the pipeline actually caught:
- **clarify** settled two choices that change the design: a card cap of 10 multi-use cards (single-use capped separately at 5) and 7-year audit retention.
- **analyze** found 3 coverage gaps: no task for optimistic locking (FR-011), none for audit retention (FR-015), and limit-raise approvals missing from the four-eyes task. All three were fixed before the final spec was written.
- A **second, independent `/speckit-analyze` run** in a fresh Claude Code session was stricter. It flagged 3 *critical* constitution issues, mainly that edge cases had no test tasks, plus gaps in task ordering and data-model coverage. `tasks.md` was fixed (45 tasks now), and the report is in [analysis.md](speckit/specs/001-virtual-card-lifecycle/analysis.md). The graded spec already covered these (Task 27 needs a test for each of the 26 edge cases). This shows why running the analysis twice is worth it.

### Why this layering
- **Objectives are observable** ("declined within 5 s"), not activities ("implement freeze"), so each one has a clear pass/fail check in §9.
- **Policy lives where it gets enforced.** Global rules (no PAN, exact money, fail-closed) sit in §3/§4 and in `agents.md` once. Per-task acceptance criteria then make them testable at the point where code is written. This avoids repeating a "security essay" in every task.
- **Edge cases are a table with two outcome columns:** what the user sees *and* what is audited. In a regulated product, both are the specified behaviour. Each row names the task that implements it, and Task 27 needs one named test per row.
- **Context is concrete** (fixtures `cust-001…`, staff `comp-a/comp-b`, named infrastructure), so an agent doesn't have to invent a test world.

### How the performance targets were chosen
All numbers are labelled as **assumed targets** for a mid-size issuer (2 M customers, 5 M cards, 20 M authorizations/month):
- **Authorization check p99 ≤ 50 ms:** card networks allow roughly 1–2 s end to end, and the processor plus network hops use most of that, so the issuer's own decision must be a small, predictable slice.
- **500 TPS sustained / 1 500 burst:** 20 M a month is about 8 TPS on average. I applied a ×10 daily peak and extra headroom for seasonal spikes.
- **Freeze → decline p99 ≤ 5 s:** freeze is a fraud-loss control, so the window must be short and *bounded*. That drove the design: outbox invalidation plus a hard 5 s cache TTL plus fail-closed.
- **Reads p95 ≤ 200 ms, writes p95 ≤ 500 ms:** a common threshold for mobile banking UX to "feel instant", including the audit write.
- **Pagination max 100 with cursors, audit export ≤ 31 days async:** these bound query cost and keep heavy work off the request path.

### How deep verification goes
Each mid-level objective has a row in §9 with four parts:
- automated test types
- fixtures
- a reconciliation or human compliance step
- a "done when" condition

Automation covers behaviour, while audit and PCI scope also need human sign-off, so both are included (V-5 PCI checklist, V-6 monthly audit sample, V-8 quarterly access review). Safety-critical properties get stronger techniques:
- **Property-based tests** for limits and money
- **Concurrency tests** for caps and spend counters
- **A canary-PAN scan** across every sink
- **Chaos tests** for fail-closed behaviour

---

## 🏦 Industry best practices and where they appear

| Practice | Where in the package |
|---|---|
| **PCI DSS scope reduction:** the service never holds the PAN or CVV; tokenization; reveal via vault token | constitution I · spec MO-5, §3.4 NFR-S1, §4.1, Tasks 12, 14, 26 · agents.md §3.1 · rules "Never" |
| **PSD2 Strong Customer Authentication** for sensitive actions (reveal, unfreeze, close, limit raise) | spec §3.4 NFR-S4, §4.8, Task 9, EC-09 |
| **Exact money arithmetic:** int64 minor units plus ISO 4217, no floats | constitution II · spec §4.2, Task 1 · agents.md §3.2 |
| **Idempotency keys** (Stripe-style semantics) | constitution III · spec §4.4, Task 7, EC-01/02/14 |
| **Optimistic concurrency** (ETag / If-Match) and atomic counters | spec §4.5, Tasks 8, 19, EC-10/15 |
| **Immutable, hash-chained audit trail written in the same transaction**, WORM anchors, 7-year retention (SOC 2, PCI DSS req. 10) | constitution IV · spec MO-6, §3.5, Tasks 6, 25, EC-22 |
| **Transactional outbox** for reliable events and cache invalidation | spec Task 10, research R-5 |
| **Fail-closed authorization** and circuit breakers | constitution VII · spec NFR-R3/R4, Tasks 16, 17, EC-16 |
| **Least privilege and separation of duties** (role matrix, four-eyes, 404 for other customers' cards) | constitution V · spec §4.8, Tasks 9, 20, 24, EC-17/18/19 |
| **GDPR data minimisation** (IDs instead of PII, pseudonymised exports) | spec NFR-S5, §4.1 |
| **Log redaction** (Luhn-based PAN detection) and no PII in metric labels | spec NFR-A4, Tasks 3, 29 · agents.md §6 |
| **Rate limiting and anti-enumeration** | spec §3.2, Task 11, EC-17/21 |
| **Daily reconciliation** of state against audit, and of processor cards against local cards | spec Task 25, V-1, V-6 |
| **SLOs with alerts and runbooks** | spec §3.1/§3.3, Task 29 |
| **Spec-driven development with traceability** (constitution → FR → MO → task → test) | speckit/ · spec §8 matrix |

---

## 🤖 How AI was used

1. **Claude Code** read the course README, `TASKS.md` and the template, then proposed a plan and gave Spec Kit pros and cons. I approved the hybrid approach.
2. `specify init speckit --integration claude` set up Spec Kit, and its `/speckit-*` skill workflows were followed in order: constitution → specify → clarify → plan → tasks → analyze.
3. **Clarify** questions were answered by me (card cap, retention period).
4. **Analyze** found 3 gaps, which were fixed in `tasks.md` before the final spec was written.
5. Claude wrote `specification.md`, `agents.md` and the rules in the course format. I reviewed the domain decisions: freeze is exempt from If-Match, limits can be lowered below current spend, and a single-use card closes on its first *approved* authorization.

6. A fresh Claude Code session in `speckit/` ran `/speckit-analyze` on its own. Its findings were fixed (see above).

## 📸 Screenshots

| | |
|---|---|
| Plan for approval: Spec Kit hybrid plan | ![plan](docs/screenshots/01-plan-approval-speckit-hybrid.png) |
| `/speckit-analyze` report from an independent session | ![analyze](docs/screenshots/02-speckit-analyze.png) |
| `specification.md`: edge-case table (§7) | ![edge cases](docs/screenshots/03-specification-edge-cases.png) |

<div align="center">

*This project was completed as part of the AI-Assisted Development course.*

</div>
