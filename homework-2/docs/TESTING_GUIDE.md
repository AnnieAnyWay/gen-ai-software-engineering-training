# Testing Guide (QA)

This guide covers the backend test suite, the sample data it uses, and a manual checklist for the UI and API. All backend commands run from `homework-2/backend`.

## 1. Test pyramid

The suite has 80 tests. Counts come from `uv run pytest --collect-only`.

```mermaid
flowchart BT
    U["<b>Unit: 58 tests</b><br/>test_ticket_model.py (16)<br/>test_categorization.py (18)<br/>test_import_csv.py (9)<br/>test_import_json.py (8)<br/>test_import_xml.py (7)"]
    A["<b>API: 12 tests</b><br/>test_ticket_api.py (12)"]
    I["<b>Integration: 5 tests</b><br/>test_integration.py (5)"]
    P["<b>Performance: 5 tests</b><br/>test_performance.py (5)"]
    U --> A --> I --> P
```

| Layer | File | Tests | Scope |
|---|---|---|---|
| Unit | `test_ticket_model.py` | 16 | Pydantic validation: field lengths, enums, tag normalization, partial updates |
| Unit | `test_categorization.py` | 18 | Classifier rules (category, priority, confidence). Note: 2 tests here go through the HTTP client |
| Unit | `test_import_csv.py` | 9 | CSV parser: columns, tags, per-row errors, malformed input |
| Unit | `test_import_json.py` | 8 | JSON parser: wrapped/single/array input, per-record errors |
| Unit | `test_import_xml.py` | 7 | XML parser, XXE rejection, malformed input |
| API | `test_ticket_api.py` | 12 | Endpoint status codes, filters, sorting, paging, update, delete, stats, health |
| Integration | `test_integration.py` | 5 | Full lifecycle, bulk import with auto-classify, concurrency, combined filters, format detection and 5 MB size limit |
| Performance | `test_performance.py` | 5 | Timing thresholds (see section 5) |

## 2. How to run

Prerequisites: Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
cd homework-2/backend

# Install runtime and dev dependencies into .venv
uv sync

# Run the full suite (pyproject sets -q by default)
uv run pytest

# Run with coverage (threshold: > 85%; current result: 96%, 80 tests passing)
uv run pytest --cov --cov-report=term --cov-report=html
# HTML report: backend/htmlcov/index.html

# Run one file
uv run pytest tests/test_ticket_api.py

# Run one test
uv run pytest tests/test_ticket_api.py::test_delete_ticket

# Verbose output with the 5 slowest durations
uv run pytest -v --durations=5

# Regenerate the sample fixtures (deterministic, seeded)
uv run python tests/fixtures/generate_samples.py
```

Notes:
- Coverage is measured on the `app` package (`[tool.coverage.run] source = ["app"]`, branch coverage on).
- Regenerating fixtures overwrites every file listed in section 3. Commit the result only if the change is intended, because tests assert exact counts (50 / 20 / 30).

## 3. Sample data

All files live in `backend/tests/fixtures/`.

| File | Records | Used for |
|---|---|---|
| `sample_tickets.csv` | 50 | Happy-path CSV import (`test_import_sample_csv`), bulk import with auto-classify, performance import timing |
| `sample_tickets.json` | 20 | Happy-path JSON import, format detection test (uploaded as `.bin`), combined filter test |
| `sample_tickets.xml` | 30 | Happy-path XML import, combined filter test |
| `invalid_tickets.csv` | 3 valid + 3 invalid | Partial failure: per-row errors reported with line numbers 5, 6, 7 |
| `invalid_tickets.json` | 3 valid + 3 invalid | Partial failure: per-record errors reported with record numbers 4, 5, 6 |
| `invalid_tickets.xml` | 3 valid + 3 invalid | Partial failure: 3 successful, 3 failed |
| `malformed.csv` | n/a | Unclosed quote. Expects HTTP 400 with "Malformed CSV" |
| `malformed.json` | n/a | Unterminated string. Expects HTTP 400 with "Invalid JSON at line" |
| `malformed.xml` | n/a | Mismatched closing tag. Expects a parse error with "Invalid XML at line" |
| `xxe_attack.xml` | n/a | External entity pointing to `file:///etc/passwd`. Must be rejected with HTTP 400 "Unsafe XML" (security test) |

Each `invalid_tickets.*` invalid row breaks one rule: bad email, empty subject with a short description, or an unknown status (`pending`).

## 4. Manual testing checklist

Start the stack first. UI: http://localhost:5173. API docs (Swagger): http://localhost:8000/docs (adjust the port if your setup differs).

### UI

- [ ] **Create with validation errors:** submit the form with an invalid email, an empty subject, and a description under the minimum length. Each field shows its own error and no ticket is created.
- [ ] **Auto-classify:** create a ticket with auto-classify on, using a subject and description like "Cannot log in / forgot password". It is categorized as `account_access`, and a confidence value and reasoning are shown.
- [ ] **Manual override, then force re-classify:** change the category by hand and save. Re-running auto-classify keeps the manual value. Forcing re-classify replaces it. The classification history shows the trigger sequence `manual_override`, `auto_classify`, `auto_classify`.
- [ ] **Import each format:** import `sample_tickets.csv` (50 created), `sample_tickets.json` (20), and `sample_tickets.xml` (30). Each import reports the correct success count.
- [ ] **Invalid import:** import `invalid_tickets.csv`. The result shows 3 successful and 3 failed, with an error per row (line 5, 6, 7).
- [ ] **Malformed import:** import `malformed.csv` or `malformed.json`. The UI shows the parser error message and creates nothing.
- [ ] **Filters:** filter by category, priority, and status together. Every visible row matches all three filters, and the count matches.
- [ ] **Search:** search for a word in a subject (for example "refund"). Only matching tickets appear. Clearing the search restores the full list.
- [ ] **Delete:** delete a ticket and confirm it disappears from the list. Reloading the page keeps it gone.
- [ ] **Mobile layout:** at 375px width (DevTools device mode) the list, form, and filters are usable, with no horizontal page scroll.
- [ ] **API down:** stop the backend and reload or perform an action in the UI. The UI shows an error message. It does not show a blank screen or a spinner that never ends. Restart the backend and confirm the UI recovers.

### API (`/docs`)

- [ ] `POST /tickets` with a valid body returns 201 and a `Location` header.
- [ ] `POST /tickets` with an invalid body returns 400 with a `details` list naming each bad field.
- [ ] `GET /tickets/{id}` for a missing ID returns 404.
- [ ] `GET /tickets?limit=0` returns 400.
- [ ] `PUT /tickets/{id}` with `status: resolved` sets `resolved_at`. Reopening clears it.
- [ ] `POST /tickets/import` with `xxe_attack.xml` returns 400 "Unsafe XML".
- [ ] `POST /tickets/import` with a file over 5 MB returns 413.

## 5. Performance benchmarks

Thresholds are asserted in `tests/test_performance.py`. The measured times are from one local run (`uv run pytest tests/test_performance.py --durations=0`) on the development machine. They time only the operation itself, not test setup.

| Operation | Test | Threshold | Measured |
|---|---|---|---|
| 1000 classifications of one short text | `test_classifier_throughput` | < 1.0 s | 0.07 s |
| 100 `POST /tickets` requests | `test_create_100_tickets_fast` | < 3.0 s | 0.15 s |
| Import 50 CSV tickets with auto-classify | `test_import_50_csv_tickets_fast` | < 1.0 s | 0.02 s |
| `GET /tickets` with 1000 tickets (sorted, limit 1000) | `test_list_with_1000_tickets_fast` | < 1.0 s | 0.05 s |
| 50 `GET /stats` requests over 250 tickets | `test_stats_with_many_tickets_fast` | < 1.0 s | 0.16 s |

Timings vary by machine. If a threshold fails on CI, check the load on the runner before changing the threshold.
