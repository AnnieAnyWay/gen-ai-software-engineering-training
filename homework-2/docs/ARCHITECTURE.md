# Architecture

Intelligent Customer Support System: a FastAPI ticket API with CSV/JSON/XML bulk import and rule-based auto-classification, plus a React + Vite + TypeScript UI. Audience: technical leads.

## 1. High-level architecture

```mermaid
flowchart LR
    UI["Browser UI<br/>React + Vite + TS<br/>(api.ts client)"] -->|"HTTP/JSON, multipart"| MW["FastAPI app (main.py)<br/>CORS allowlist + error handlers"]
    MW --> R["routes.py<br/>/tickets, /tickets/import,<br/>/auto-classify, /stats, /health"]
    R --> S["TicketService (service.py)"]
    S --> C["classifier.py<br/>weighted keyword rules"]
    S --> I["importers.py<br/>CSV / JSON / XML (defusedxml)"]
    S --> M["models.py<br/>Pydantic schemas"]
    S --> Repo["TicketRepository (repository.py)<br/>in-memory dicts, threading.RLock"]
    S -. "JSON log line" .-> L[("logger<br/>tickets.classification")]
```

Layering is strict: routes only translate HTTP to service calls, the service owns business rules, the repository owns storage and concurrency.

## 2. Components

### Backend (`backend/app/`)

| Module | Responsibility |
|---|---|
| `main.py` | `create_app(repo=None)` factory (tests inject a fresh repository). Builds one `TicketService` on `app.state.service`. Adds `CORSMiddleware` with origins from `CORS_ORIGINS` (comma-separated; default `http://localhost:5173,http://127.0.0.1:5173`). Registers uniform error handlers: `RequestValidationError` becomes **400** `{"error": "Validation failed", "details": [{"field", "message"}]}` for body, query and path; any `HTTPException` becomes `{"error": detail}`. `LOG_LEVEL` sets logging. |
| `routes.py` | `POST /tickets?auto_classify=`, `POST /tickets/import?auto_classify=` (multipart; reads at most 5 MB + 1 byte, 413 if over, 400 on `ImportFileError`), `GET /tickets` (filters, sort, limit/offset), `GET/PUT/DELETE /tickets/{id}`, `POST /tickets/{id}/auto-classify?force=`, `GET /tickets/{id}/classification-history`, `GET /stats`, `GET /health`. Service is resolved through a `Depends(get_service)` dependency; `TicketNotFound` maps to 404. |
| `service.py` | `TicketService`: create (optional classify), partial update, delete, `auto_classify`, history, `import_file`. Keeps `resolved_at` consistent with status (set on resolved/closed, cleared on reopen). Every classification decision is stored as a `ClassificationEvent` and emitted as one JSON log line. |
| `classifier.py` | Pure function `classify(subject, description) -> Classification`. See below. |
| `importers.py` | Format detection (extension, content type, then content sniffing), decoding, and parsing into `RawRecord(data, line, errors)`. CSV, JSON and XML (via `defusedxml`). Enforces `MAX_IMPORT_BYTES = 5 MB`. File-level problems raise `ImportFileError`; row-level problems are attached to the record. |
| `repository.py` | `TicketRepository`: `dict[id, Ticket]` + `dict[id, list[ClassificationEvent]]` guarded by one `threading.RLock`. `get`/`list` return deep copies so callers cannot mutate stored state. `TicketFilter.matches` implements category/priority/status/source/assignee/tag/free-text filters; `SORT_KEYS` covers created_at, updated_at, priority, subject. `stats()` aggregates counts, overrides and average confidence. |
| `models.py` | Enums (`Category`, `Priority`, `Status`, `Source`, `DeviceType`), `TicketCreate`, `TicketUpdate` (all optional), `Ticket`, `Metadata`, `Classification`, `ClassificationEvent`, `ClassifyResponse`, `ImportSummary`, `TicketList`. Input models use `extra="forbid"`; tags are normalised (max 20, 50 chars each). |

### Classifier rules

- **Category**: each category has `(phrase, weight)` rules matched case-insensitively on word boundaries over `subject + description` (curly apostrophes and `cant` normalised). Scores are summed per category; ties break in the order account_access, billing_question, bug_report, technical_issue, feature_request. No hits gives `other` with confidence 0.3.
- **Bug vs technical issue**: a `bug_report` requires reproduction steps (`steps to reproduce`, `step 1`, numbered list, `expected/actual result`, ...). With steps it gets +3; without them its score and keywords move to `technical_issue`.
- **Priority**: first matching tier wins in the order **urgent > high > low** (e.g. "can't access", "critical", "production down", "security" / "important", "blocking", "asap" / "minor", "cosmetic", "typo"). No match gives **medium**. Priority confidence is 0.9 on a match, 0.6 for the default.
- **Confidence**:
  - `dominance = (top - second) / top`, `strength = min(1, top / 6)`
  - `category_confidence = min(0.95, round(0.35 + 0.6 * (0.5*dominance + 0.5*strength), 2))`
  - `confidence = round((category_confidence + priority_confidence) / 2, 2)`
- Output includes human-readable `reasoning` (score breakdown and matched keywords) and `keywords_found`.

### Frontend (`frontend/src/`)

- `api.ts`: thin `fetch` wrapper; base URL from `VITE_API_URL` (default `http://localhost:8000`). Non-2xx responses become `ApiError(status, error, details)` using the backend's single error shape, so field errors render next to form inputs. Network failure gives a clear "Cannot reach the API" error.
- `App.tsx` orchestrates state; components: `TicketTable`, `FiltersBar`, `TicketForm`, `TicketDetail` (classify / force re-classify, history), `ImportDialog`, `Badges`, `Modal`, `Toasts`. `types.ts` mirrors backend models; `validation.ts` does client-side checks before submit (server remains authoritative).

## 3. Sequence: bulk import with auto-classify

```mermaid
sequenceDiagram
    participant UI as Browser (ImportDialog)
    participant R as routes.py
    participant S as TicketService
    participant I as importers.py
    participant C as classifier
    participant Repo as TicketRepository
    UI->>R: POST /tickets/import?auto_classify=true (multipart)
    R->>R: read <= 5 MB + 1 byte (else 413)
    R->>S: import_file(bytes, filename, content_type, true)
    S->>I: parse_file()
    I-->>S: format, [RawRecord] (or ImportFileError -> 400)
    loop each record
        alt record has parse errors
            S->>S: add ImportRecordError(record, line, errors)
        else
            S->>S: TicketCreate.model_validate(data)
            alt ValidationError
                S->>S: add ImportRecordError
            else valid
                S->>C: classify(subject, description)
                C-->>S: Classification
                S->>S: explicit category/priority from file wins
                S->>Repo: add(ticket)
                S->>Repo: log_event(on_import)
                S->>S: JSON log line
            end
        end
    end
    S-->>R: ImportSummary(total, successful, failed, created_ids, errors)
    R-->>UI: 200 summary
```

## 4. Sequence: auto-classify an existing ticket

```mermaid
sequenceDiagram
    participant UI as Browser (TicketDetail)
    participant R as routes.py
    participant S as TicketService
    participant C as classifier
    participant Repo as TicketRepository
    UI->>R: POST /tickets/{id}/auto-classify?force=false|true
    R->>S: auto_classify(id, force)
    S->>Repo: get(id) (404 if missing)
    S->>C: classify(subject, description)
    C-->>S: Classification
    alt force or not manual_override
        S->>S: apply category/priority, manual_override=false
    else manual override present
        S->>S: keep agent's values, store suggestion only
    end
    S->>Repo: save(ticket)
    S->>Repo: log_event(auto_classify, applied, previous values)
    S-->>R: ClassifyResponse(applied, ticket, reasoning, ...)
    R-->>UI: 200
```

`manual_override` is set when a client sends category/priority on create, or changes them via PUT (logged as a `manual_override` event).

## 5. Design decisions and trade-offs

| Decision | Why | Cost |
|---|---|---|
| In-memory storage behind `TicketRepository` | Zero setup, fast tests; the service only uses `add/save/get/list/delete/log_event/stats`, so a SQL/Document-backed implementation can be swapped in via `create_app(repo=...)` | Data lost on restart; single process only |
| Rule-based classifier, not ML | Explainable (reasoning + keywords), deterministic, testable, no training data or model hosting | Limited recall on unseen wording; rules need manual tuning |
| Per-record import validation | One bad row does not fail the file; the summary reports record number and line per error | Partial imports are not transactional (no all-or-nothing mode) |
| Partial PUT (`exclude_unset`) | UI sends only changed fields; `assigned_to: null` explicitly unassigns | Semantics are PATCH-like under a PUT verb |
| Validation errors as 400 with one shape | Body, query, path and import errors all use `{error, details[{field, message}]}`; the UI has one error renderer | Deviates from FastAPI's default 422 |
| Explicit client category/priority wins | Human judgment beats heuristics; classifier result is still stored and logged with `applied=false` | Stale overrides persist until `force=true` |

## 6. Security

- **XML**: `defusedxml` rejects XXE, external entities and entity-expansion ("billion laughs") payloads.
- **Upload cap**: 5 MB, enforced in the route (bounded read) and again in `parse_file`.
- **Strict input**: Pydantic models with `extra="forbid"`, email validation, enum checks, length limits and tag normalisation.
- **CORS**: explicit allowlist via `CORS_ORIGINS`; no wildcard by default.
- **Auditability**: every classification decision (trigger, result, confidence, applied, previous values) is stored in history and logged as a structured JSON line on `tickets.classification`.
- **Gap: no authentication or authorization.** Any client that can reach the API can read, modify, delete and import tickets. Also no rate limiting. Must be added (e.g. OAuth2/JWT + roles) before any non-local deployment.

## 7. Performance

- Filtering is an O(n) scan in memory, followed by an O(m log m) sort of matches; adequate for thousands of tickets, not millions.
- Lock scope is minimal: the RLock covers dict access and the filter scan; sorting, deep copies and stats aggregation run outside the lock on snapshots. Classification runs outside the lock (pure function, precompiled regexes).
- Thresholds asserted in `backend/tests/test_performance.py`:

| Scenario | Threshold |
|---|---|
| 1000 classifications | < 1 s |
| 100 ticket creates via API | < 3 s |
| Import 50-ticket CSV with auto-classify | < 1 s |
| List 1000 tickets sorted by priority | < 1 s |
| 50 `/stats` calls | < 1 s |

- **Scaling path**: (1) replace the repository with a database (indexes on category/priority/status/assignee, full-text search for `q`); (2) run multiple stateless API workers once state is external; (3) move large imports to a background job queue with progress reporting; (4) cache or precompute `/stats`.
