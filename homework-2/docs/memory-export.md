# claude-mem export: Homework 2 memory entries

Project: `gen-ai-software-engineering-training` · Plugin: [claude-mem](https://github.com/thedotmack/claude-mem) v17.2.0 · Saved: 2026-12-03

Exported from claude-mem. The search `HW2` in this project returns all 7 observations (#1–#7):

| ID | Title | Purpose |
|----|-------|---------|
| #1 | HW2 stack decision: FastAPI + React/Vite/TS + claude-mem | Chosen stack, extras, layout, branch/PR target |
| #2 | HW2 ticket model constraints | Field rules (lengths, enums, email, metadata) |
| #3 | HW2 classification rules and override policy | Category keywords, priority keywords, confidence, manual override, decision log |
| #4 | HW2 API endpoint map and import formats | All endpoints; CSV/JSON/XML import conventions |
| #5 | HW2 test layout and coverage target | 8 test files with minimum counts, fixtures, coverage target |
| #6 | HW2 docs plan: a different AI model per doc | Which model writes which doc, Mermaid diagram plan |
| #7 | Pitfalls: gh in fork clone defaulted to upstream; claude-mem needs Bun | Recurring problems and their fixes |

Screenshots:
- `screenshots/memory-plugin-active.png`: claude-mem installed and active (`/plugin` → Installed)
- `screenshots/memory-entries.png`: the claude-mem viewer's Memory tab showing the 7 HW2 entries

## Entry contents

**#1 HW2 stack decision.** Backend Python 3.13 + FastAPI (Go is not allowed in HW2; only Node/Python/Java), front-end React + Vite + TypeScript, memory plugin claude-mem. Extras: Docker Compose, dashboard stats (`GET /stats`). Storage in-memory. Layout `homework-2/backend`, `homework-2/frontend`, `homework-2/docs`. Branch `homework-2-submission`; the PR targets the fork's `main` (always pass `gh -R`).

**#2 Ticket model constraints.** `subject` 1–200 chars, `description` 10–2000, valid `customer_email`; enums for category, priority, status, `metadata.source`, `metadata.device_type`; `resolved_at` set automatically when the status becomes resolved; validation with Pydantic, with the same rules in the UI.

**#3 Classification rules.** Weighted keywords per category (`bug_report` needs reproduction steps). Priority: urgent = "can't access", "critical", "production down", "security"; high = "important", "blocking", "asap"; low = "minor", "cosmetic", "suggestion"; medium = default. Returns category, priority, confidence 0–1, reasoning, keywords. A manual edit sets `manual_override`; every decision is logged (`GET /tickets/:id/classification-history`).

**#4 API map and import formats.** CRUD on `/tickets`, `POST /tickets/import` (max 5 MB), `POST /tickets/:id/auto-classify`, `GET /stats`. CSV tags are `;`-separated with `metadata_*` columns; JSON accepts a list or `{"tickets": [...]}`; XML is parsed with `defusedxml`. Each record is validated separately and the summary lists per-row errors; a malformed file returns 400.

**#5 Test layout.** pytest + TestClient + pytest-cov, target >90%. `test_ticket_api` 11, `test_ticket_model` 9, `test_import_csv` 6, `test_import_json` 5, `test_import_xml` 5, `test_categorization` 10, `test_integration` 5 (including 50 concurrent requests), `test_performance` 5. Fixtures: 50 CSV / 20 JSON / 30 XML tickets plus invalid files.

**#6 Docs plan.** README by Opus, API_REFERENCE by a Sonnet subagent, ARCHITECTURE by a Fable subagent, TESTING_GUIDE by a Haiku subagent; 5 Mermaid diagrams in total.

**#7 Pitfalls.** (1) `gh` in the fork clone defaulted to the upstream repo, which led to a wrong PR-body overwrite. Fix: `gh repo set-default` plus an explicit `-R`. Reviewers must be collaborators. (2) Every claude-mem save failed with "worker could not complete this request" because the worker needs **Bun** (`bun:sqlite`). Fix: `brew install oven-sh/bun/bun`.
