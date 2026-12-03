# 🎧 Homework 2: Intelligent Customer Support System

> **Student Name**: Anna Palashevska
> **Date Submitted**: 2026-12-03
> **AI Tools Used**: Claude Code (Opus 5.5, plus Sonnet / Fable / Haiku subagents for docs), claude-mem memory plugin

A support-ticket system for agents: import tickets from CSV/JSON/XML, classify them automatically by category and priority, and manage them in a web UI.

## ✨ Features

- **Ticket API** (FastAPI): create/read/update/delete with Pydantic validation, filtering by category/priority/status/source/assignee/tag, full-text search, sorting, paging
- **Bulk import** from CSV, JSON and XML. Each record is validated on its own, so the summary lists every failed row with field-level errors. Malformed files return `400`, files over 5 MB return `413`, and XML entity/DTD attacks are blocked (`defusedxml`)
- **Auto-classification**: weighted keyword rules give category, priority, a confidence from 0 to 1, reasoning and the keywords found. It can run on create/import. Manual overrides are respected unless `force=true`, and every decision goes to a per-ticket log plus structured JSON logs
- **Web UI** (React + Vite + TypeScript): filters, create/edit forms with client-side validation, detail panel with classification and decision log, drag-and-drop import with an error summary, toasts, dashboard stats, works on mobile
- **Tests**: 80 pytest tests, **96% coverage**
- **Docker Compose** for running both services together

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["React UI<br/>(Vite, :5173)"] -- "fetch JSON / multipart" --> API["FastAPI routes<br/>(:8000)"]
    API --> SVC[TicketService]
    SVC --> CLS["Classifier<br/>(keyword rules)"]
    SVC --> IMP["Importers<br/>CSV · JSON · XML"]
    SVC --> REPO[("TicketRepository<br/>in-memory, thread-safe")]
    SVC -. "JSON decision log" .-> LOG[[logs]]
```

More detail in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 🚀 Setup

Full step-by-step guide: **[HOWTORUN.md](HOWTORUN.md)**. One-command demo: `./demo/run.sh`.

Requirements: Python 3.12+ with [uv](https://docs.astral.sh/uv/), Node 20+.

```bash
# Backend: http://localhost:8000 (interactive docs at /docs)
cd backend
uv sync
uv run uvicorn app.main:app --reload

# Frontend: http://localhost:5173
cd frontend
npm install
npm run dev
```

Load demo data (100 tickets):

```bash
cd backend/tests/fixtures
for f in sample_tickets.csv sample_tickets.json sample_tickets.xml; do
  curl -F "file=@$f" "http://localhost:8000/tickets/import?auto_classify=true"; echo
done
```

Or use **Import** in the UI.

**Docker:** `docker compose up --build` serves the UI at http://localhost:8080 and the API at http://localhost:8000.

| Variable | Where | Default |
|----------|-------|---------|
| `CORS_ORIGINS` | backend | `http://localhost:5173,http://127.0.0.1:5173` |
| `LOG_LEVEL` | backend | `INFO` |
| `VITE_API_URL` | frontend (build time) | `http://localhost:8000` |

## 🧪 Tests

```bash
cd backend
uv run pytest                                   # 80 tests
uv run pytest --cov --cov-report=term --cov-report=html   # coverage → htmlcov/
```

![coverage](docs/screenshots/test_coverage.png)

Details, a manual test checklist and benchmarks are in [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md).

## 📁 Project structure

```
homework-2/
├── backend/
│   ├── app/
│   │   ├── main.py          # app factory, CORS, uniform error responses
│   │   ├── routes.py        # HTTP endpoints
│   │   ├── service.py       # lifecycle, classification, import orchestration
│   │   ├── classifier.py    # rule-based category + priority
│   │   ├── importers.py     # CSV / JSON / XML parsers
│   │   ├── repository.py    # thread-safe in-memory store, filters, stats
│   │   └── models.py        # Pydantic models and enums
│   ├── tests/               # 8 test files + fixtures/ (sample and invalid data)
│   └── Dockerfile
├── frontend/
│   ├── src/                 # App.tsx, api.ts, validation.ts, components/
│   └── Dockerfile
├── docs/
│   ├── API_REFERENCE.md · ARCHITECTURE.md · TESTING_GUIDE.md
│   ├── memory-export.md     # claude-mem entries
│   └── screenshots/
└── docker-compose.yml
```

## 📚 Documentation

| Doc | Audience | Written by |
|-----|----------|------------|
| README.md | Developers | Claude Opus 5.5 |
| [API_REFERENCE.md](docs/API_REFERENCE.md) | API consumers | Claude Sonnet subagent |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Technical leads | Claude Fable subagent |
| [TESTING_GUIDE.md](docs/TESTING_GUIDE.md) | QA engineers | Claude Haiku subagent |

## 🖥️ UI

![UI](docs/screenshots/ui.png)

## 🤖 How AI was used (Context · Model · Prompt)

All code, tests and docs were written with Claude Code. I set direction, made the decisions and checked every result.

**Context.** Before any code was written, the project's key decisions were stored in claude-mem: stack, ticket model rules, classification rules, API map, test layout and docs plan. Each session started from that memory plus `TASKS.md` and the existing code, so prompts stayed short ("Where are we with Homework 2 and what's next? Check memory.") without losing accuracy. Subagents got focused context: only the modules they needed and the exact facts to document (for example "validation errors are 400, not 422").

**Model.** Each model was matched to its job:

| Work | Model | Why |
|------|-------|-----|
| Backend, tests, frontend, README, integration | Claude Opus 5.5 | Most capable; multi-file design and debugging |
| API_REFERENCE.md | Claude Sonnet (subagent) | Long, precise, code-derived reference |
| ARCHITECTURE.md | Claude Fable (subagent) | Design reasoning and trade-off writing |
| TESTING_GUIDE.md | Claude Haiku (subagent) | Structured, checklist-style doc; fast and cheap |

**Prompt.** Prompts named the files to read, the required output and the limits ("do not modify other files", "use real test counts from `pytest --collect-only`", "report measured timings"). Example prompt for the testing guide subagent: *"Read backend/tests/ … Must include a Mermaid test pyramid with real counts, how to run, a sample data table, a manual UI/API checklist, and a benchmark table with timings measured by running `pytest tests/test_performance.py --durations=0`."*

**What I verified myself**
- Ran the full suite and coverage (80 passed, 96%) after every change; the AI-written tests passed on the first run, and I read them to make sure the assertions check behaviour rather than restate the implementation.
- Ran the UI against the real API with the sample data, and captured screenshots at desktop and narrow widths.
- Ran `demo/api-demo.sh` end to end: manual override kept, partial import, malformed file returns 400.
- Spot-checked the subagents' docs against the code: 400 vs 422, Mermaid diagram count, endpoint list.

**Challenges and fixes**

| Challenge | Fix |
|-----------|-----|
| claude-mem saves failed: "worker could not complete this request" | Its worker needs Bun (`bun:sqlite`); `brew install oven-sh/bun/bun` (saved to memory as a pitfall) |
| `gh` in the fork clone defaulted to the upstream repo and overwrote the wrong PR body | `gh repo set-default` plus an explicit `-R` on every call (saved to memory) |
| Telling `bug_report` apart from `technical_issue` (both use "error", "broken") | `bug_report` requires reproduction steps; otherwise the score counts toward `technical_issue`, and the reasoning says so |
| Re-classifying could overwrite agents' manual choices | A manual edit sets `manual_override`; auto-classify only suggests unless `force=true`, and both paths are logged |
| XML import could be abused (XXE, billion laughs) | `defusedxml` rejects DTDs/entities; covered by `xxe_attack.xml` |
| FastAPI returns 422 with a different error shape | Custom handler returns 400 with the same `{error, details}` shape everywhere, which the UI maps to form fields |
| Headless screenshots at 390px were clipped | Headless Chrome's minimum width was the cause, not the CSS; checked the layout at 600px |

## 🧠 Memory plugin

**Plugin:** [claude-mem](https://github.com/thedotmack/claude-mem) v17.2.0 for Claude Code.

**Install**

```bash
brew install oven-sh/bun/bun          # the claude-mem worker needs Bun (bun:sqlite)
# in Claude Code:
/plugin marketplace add thedotmack/claude-mem
/plugin install claude-mem
```

Restart Claude Code and confirm it under `/plugin` → Installed.

**What's stored:** 7 durable entries tagged `HW2`: stack decision, ticket model constraints, classification and override rules, API map and import formats, test layout and coverage target, docs plan (which model writes which doc), and recurring pitfalls with fixes. The full text is in [docs/memory-export.md](docs/memory-export.md).

**Workflow:** decisions were saved as they were made in the first session. A later session started cold with *"Where are we with Homework 2 and what's next? Check memory."* From the stored entries, the agent rebuilt the status (done: backend; to do: tests, sample data, UI, docs) and the plan (test counts, model for each doc), then carried on without the project context being pasted again.

**Reproduce:** install as above and search `HW2` in the claude-mem viewer or with its search tool. The memory database lives in the user's home directory and isn't committed (it holds machine-local paths), so the export file is the shared copy.

| Evidence | File |
|----------|------|
| Plugin installed and active | [memory-plugin-active.png](docs/screenshots/memory-plugin-active.png) |
| 7 HW2 memory entries | [memory-entries.png](docs/screenshots/memory-entries.png) |
| Recall in a new session | [memory-recall-session.png](docs/screenshots/memory-recall-session.png) |

---

<div align="center">

*This project was completed as part of the AI-Assisted Development course.*

</div>
