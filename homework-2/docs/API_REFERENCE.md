# API Reference

REST API for support tickets: CRUD, bulk import (CSV/JSON/XML), rule-based auto-classification and stats.

- Base URL: `http://localhost:8000`
- Interactive docs: `http://localhost:8000/docs` (Swagger UI), `/redoc`, `/openapi.json`
- Content type: `application/json` (except import, which is `multipart/form-data`)
- Auth: none. CORS allows `http://localhost:5173` and `http://127.0.0.1:5173` by default (override with `CORS_ORIGINS`, comma-separated).
- Storage is in memory; data is lost on restart.
- Timestamps are ISO 8601 UTC. Ticket IDs are UUID strings.

## Endpoints

| Method | Path | Success | Description |
|---|---|---|---|
| POST | `/tickets` | 201 | Create a ticket (`?auto_classify`) |
| POST | `/tickets/import` | 200 | Bulk import CSV/JSON/XML (`?auto_classify`) |
| GET | `/tickets` | 200 | List with filters, search, sort, pagination |
| GET | `/tickets/{id}` | 200 | Get one ticket |
| PUT | `/tickets/{id}` | 200 | Partial update |
| DELETE | `/tickets/{id}` | 204 | Delete |
| POST | `/tickets/{id}/auto-classify` | 200 | Classify an existing ticket (`?force`) |
| GET | `/tickets/{id}/classification-history` | 200 | Classification decision log |
| GET | `/stats` | 200 | Aggregate counts |
| GET | `/health` | 200 | Liveness check |

### POST /tickets

Creates a ticket. Query: `auto_classify` (bool, default `false`) runs the classifier on creation.

Without `auto_classify`, missing `category` defaults to `other` and `priority` to `medium`. With it, the classifier fills category/priority; values you send explicitly win and set `manual_override: true` (the classifier result is still stored in `classification`). Response includes a `Location: /tickets/{id}` header.

```bash
curl -X POST 'http://localhost:8000/tickets?auto_classify=true' \
  -H 'Content-Type: application/json' \
  -d '{
    "customer_id": "C-1001",
    "customer_email": "dana@example.com",
    "customer_name": "Dana Okafor",
    "subject": "Cannot log in after password reset",
    "description": "I cannot access my account after the password reset. Login says invalid credentials.",
    "tags": ["VIP", "login"],
    "metadata": {"source": "web_form", "browser": "Chrome 131", "device_type": "desktop"}
  }'
```

Response `201`:

```json
{
  "id": "5b0c1c9e-6c0e-4d0e-9a53-2f6f3f0b7a11",
  "customer_id": "C-1001",
  "customer_email": "dana@example.com",
  "customer_name": "Dana Okafor",
  "subject": "Cannot log in after password reset",
  "description": "I cannot access my account after the password reset. Login says invalid credentials.",
  "category": "account_access",
  "priority": "high",
  "status": "new",
  "created_at": "2026-12-03T10:15:00.123456Z",
  "updated_at": "2026-12-03T10:15:00.123456Z",
  "resolved_at": null,
  "assigned_to": null,
  "tags": ["vip", "login"],
  "metadata": {"source": "web_form", "browser": "Chrome 131", "device_type": "desktop"},
  "classification": {
    "category": "account_access",
    "priority": "high",
    "confidence": 0.85,
    "category_confidence": 0.9,
    "priority_confidence": 0.8,
    "reasoning": "...",
    "keywords_found": ["access my account", "login"],
    "classified_at": "2026-12-03T10:15:00.120000Z"
  },
  "manual_override": false
}
```

(Classifier values above are illustrative.)

### POST /tickets/import

Multipart upload, field name `file`. Query: `auto_classify` (bool, default `false`) classifies every imported ticket (history trigger `on_import`). Max size 5 MB (else `413`). See [Import file formats](#import-file-formats).

Each record is validated independently: valid records are created, invalid ones are reported in `errors`, and the request still returns `200`. A file that cannot be parsed as a whole (empty, bad encoding/syntax, no tickets, unsafe XML) returns `400`.

```bash
curl -X POST 'http://localhost:8000/tickets/import?auto_classify=true' \
  -F 'file=@sample_tickets.csv'
```

Response `200` (`ImportSummary`):

```json
{
  "format": "csv",
  "total": 3,
  "successful": 2,
  "failed": 1,
  "created_ids": ["5b0c1c9e-...", "a91d77f2-..."],
  "errors": [
    {
      "record": 3,
      "line": 4,
      "errors": [
        {"field": "customer_email", "message": "value is not a valid email address: ..."},
        {"field": "description", "message": "String should have at least 10 characters"}
      ]
    }
  ]
}
```

`record` is the 1-based record number; `line` is the CSV line (header = line 1) and `null` for JSON/XML.

### GET /tickets

Query parameters (all optional):

| Param | Type | Notes |
|---|---|---|
| `category` | enum, repeatable | `?category=bug_report&category=technical_issue` (OR within a param) |
| `priority` | enum, repeatable | |
| `status` | enum, repeatable | |
| `source` | enum | Matches `metadata.source` |
| `assigned_to` | string | Agent name. Empty string (`assigned_to=`) means unassigned |
| `tag` | string | Ticket has this tag |
| `q` | string, max 200 | Text search over subject, description, customer |
| `sort` | `created_at` \| `updated_at` \| `priority` \| `subject` | Default `created_at` |
| `order` | `asc` \| `desc` | Default `desc`. For `sort=priority`, `desc` lists most urgent first |
| `limit` | int 1-1000 | Default 100 |
| `offset` | int >= 0 | Default 0 |

```bash
curl 'http://localhost:8000/tickets?category=bug_report&priority=urgent&priority=high&assigned_to=&q=crash&sort=priority&limit=20&offset=0'
```

Response `200` (`TicketList`):

```json
{
  "total": 42,
  "limit": 20,
  "offset": 0,
  "items": [ { "id": "5b0c1c9e-...", "subject": "App crashes on save", "...": "..." } ]
}
```

`total` is the number of matches before pagination.

### GET /tickets/{id}

```bash
curl http://localhost:8000/tickets/5b0c1c9e-6c0e-4d0e-9a53-2f6f3f0b7a11
```

Response `200`: a `Ticket` (see POST /tickets). `404` if unknown.

### PUT /tickets/{id}

Partial update: only the fields you send change (all `TicketUpdate` fields are optional). Notes:

- Changing `category` and/or `priority` to a different value sets `manual_override: true` and logs a `manual_override` history event.
- `assigned_to: null` unassigns. Other fields set to `null` are ignored.
- `status` of `resolved`/`closed` sets `resolved_at`; moving back to an open status clears it.
- `updated_at` is refreshed. Unknown fields are rejected (`400`).

```bash
curl -X PUT http://localhost:8000/tickets/5b0c1c9e-6c0e-4d0e-9a53-2f6f3f0b7a11 \
  -H 'Content-Type: application/json' \
  -d '{"status": "in_progress", "assigned_to": "agent.lopez", "priority": "urgent"}'
```

Response `200`: the updated `Ticket` (`"priority": "urgent"`, `"manual_override": true`, `"assigned_to": "agent.lopez"`, `"status": "in_progress"`).

### DELETE /tickets/{id}

```bash
curl -X DELETE http://localhost:8000/tickets/5b0c1c9e-6c0e-4d0e-9a53-2f6f3f0b7a11
```

Response `204`, empty body. `404` if unknown.

### POST /tickets/{id}/auto-classify

Runs the classifier on the ticket's subject and description and stores the result in `classification`. Query: `force` (bool, default `false`).

- If the ticket has `manual_override: true` and `force=false`, category/priority are left unchanged and `applied` is `false`.
- Otherwise the new category/priority are applied, `manual_override` is reset to `false`, and `applied` is `true`.
- Every call adds a `auto_classify` event to the history.

```bash
curl -X POST 'http://localhost:8000/tickets/5b0c1c9e-6c0e-4d0e-9a53-2f6f3f0b7a11/auto-classify?force=true'
```

Response `200`:

```json
{
  "ticket_id": "5b0c1c9e-6c0e-4d0e-9a53-2f6f3f0b7a11",
  "category": "account_access",
  "priority": "high",
  "confidence": 0.85,
  "category_confidence": 0.9,
  "priority_confidence": 0.8,
  "reasoning": "...",
  "keywords_found": ["access my account", "login"],
  "applied": true,
  "ticket": { "id": "5b0c1c9e-...", "...": "..." }
}
```

### GET /tickets/{id}/classification-history

Returns the decision log (oldest first) as an array of `ClassificationEvent`.

```bash
curl http://localhost:8000/tickets/5b0c1c9e-6c0e-4d0e-9a53-2f6f3f0b7a11/classification-history
```

```json
[
  {
    "timestamp": "2026-12-03T10:15:00.121Z",
    "trigger": "on_create",
    "category": "account_access",
    "priority": "high",
    "confidence": 0.85,
    "keywords_found": ["login"],
    "applied": true,
    "previous_category": null,
    "previous_priority": null,
    "note": null
  },
  {
    "timestamp": "2026-12-03T10:20:00.000Z",
    "trigger": "manual_override",
    "category": "account_access",
    "priority": "urgent",
    "confidence": null,
    "keywords_found": [],
    "applied": true,
    "previous_category": "account_access",
    "previous_priority": "high",
    "note": "category/priority changed by an agent"
  }
]
```

### GET /stats

```bash
curl http://localhost:8000/stats
```

```json
{
  "total": 42,
  "open": 30,
  "unassigned": 12,
  "by_category": {"account_access": 8, "technical_issue": 10, "billing_question": 6, "feature_request": 5, "bug_report": 7, "other": 6},
  "by_priority": {"urgent": 4, "high": 12, "medium": 20, "low": 6},
  "by_status": {"new": 15, "in_progress": 10, "waiting_customer": 5, "resolved": 7, "closed": 5},
  "by_source": {"web_form": 14, "email": 10, "api": 8, "chat": 6, "phone": 4},
  "classified": 30,
  "manual_overrides": 3,
  "avg_confidence": 0.74
}
```

`open` counts `new`, `in_progress`, `waiting_customer`. `unassigned` counts open tickets with no assignee. `avg_confidence` is `null` when no ticket is classified. All enum keys are always present (zero-filled).

### GET /health

```bash
curl http://localhost:8000/health
```

```json
{"status": "ok", "tickets": 42}
```

## Data models

### Enums

| Enum | Values |
|---|---|
| Category | `account_access`, `technical_issue`, `billing_question`, `feature_request`, `bug_report`, `other` |
| Priority | `urgent`, `high`, `medium`, `low` |
| Status | `new`, `in_progress`, `waiting_customer`, `resolved`, `closed` |
| Source | `web_form`, `email`, `api`, `chat`, `phone` |
| DeviceType | `desktop`, `mobile`, `tablet` |

### TicketCreate (request body of POST /tickets; also each imported record)

Unknown fields are rejected. Strings are whitespace-trimmed.

| Field | Type | Required | Constraints / default |
|---|---|---|---|
| `customer_id` | string | yes | 1-100 chars |
| `customer_email` | string | yes | valid email |
| `customer_name` | string | yes | 1-200 chars |
| `subject` | string | yes | 1-200 chars |
| `description` | string | yes | 10-2000 chars |
| `category` | Category | no | default `other` (or classifier result with `auto_classify`) |
| `priority` | Priority | no | default `medium` (or classifier result) |
| `status` | Status | no | default `new` |
| `assigned_to` | string | no | 1-100 chars |
| `tags` | string[] | no | default `[]`; see tag rules |
| `metadata` | Metadata | no | default `{"source": "api"}` |

Tag rules: each tag is trimmed and lowercased, empties and duplicates are dropped (order kept), max 50 chars per tag, max 20 tags. A string such as `"a;b"` or `"a,b"` is also accepted and split.

### TicketUpdate (request body of PUT)

Same fields as TicketCreate, all optional, with the same constraints (`tags` is `null`-able and normalized the same way). Nothing is required; unknown fields are rejected.

### Metadata

| Field | Type | Constraints |
|---|---|---|
| `source` | Source | default `api` |
| `browser` | string | max 200 chars, optional |
| `device_type` | DeviceType | optional |

Unknown fields are rejected.

### Ticket (response)

| Field | Type | Notes |
|---|---|---|
| `id` | string | UUID, server-generated |
| `customer_id`, `customer_email`, `customer_name`, `subject`, `description` | string | as submitted |
| `category` | Category | |
| `priority` | Priority | |
| `status` | Status | |
| `created_at`, `updated_at` | datetime | |
| `resolved_at` | datetime \| null | set while status is `resolved`/`closed` |
| `assigned_to` | string \| null | |
| `tags` | string[] | normalized |
| `metadata` | Metadata | |
| `classification` | Classification \| null | latest classifier result, `null` if never classified |
| `manual_override` | bool | `true` if category/priority were set by a client/agent |

### Classification

| Field | Type |
|---|---|
| `category` | Category |
| `priority` | Priority |
| `confidence` | float 0-1 |
| `category_confidence` | float 0-1 |
| `priority_confidence` | float 0-1 |
| `reasoning` | string |
| `keywords_found` | string[] |
| `classified_at` | datetime |

### ClassificationEvent

| Field | Type | Notes |
|---|---|---|
| `timestamp` | datetime | |
| `trigger` | string | `on_create`, `on_import`, `auto_classify`, `manual_override` |
| `category`, `priority` | enum | value proposed (or set, for `manual_override`) |
| `confidence` | float \| null | `null` for manual overrides |
| `keywords_found` | string[] | |
| `applied` | bool | whether the ticket's category/priority were actually changed to these values |
| `previous_category`, `previous_priority` | enum \| null | |
| `note` | string \| null | |

### ImportSummary

| Field | Type | Notes |
|---|---|---|
| `format` | `"csv"` \| `"json"` \| `"xml"` | detected format |
| `total` | int | records found |
| `successful`, `failed` | int | |
| `created_ids` | string[] | IDs of created tickets |
| `errors` | `{record, line, errors[{field, message}]}[]` | per-record failures |

### TicketList

`{"total": int, "limit": int, "offset": int, "items": Ticket[]}`

## Import file formats

Maximum 5 MB, UTF-8 (a BOM is accepted). Fields follow `TicketCreate`; empty values are treated as missing (defaults apply). Records are validated one by one.

**Format detection** (first match wins): file extension (`.csv`, `.json`, `.xml`), then the part's Content-Type (contains `json`, `xml` or `csv`), then content sniffing: first non-whitespace char `{` or `[` means JSON, `<` means XML, anything else CSV.

### CSV

RFC 4180: comma-separated, double-quote quoting, header row required. Header names are case-insensitive. Columns: `customer_id`, `customer_email`, `customer_name`, `subject`, `description`, `category`, `priority`, `status`, `assigned_to`, `tags`, `metadata_source`, `metadata_browser`, `metadata_device_type`. Tags are `;`-separated inside one field. Rows with more values than header columns are reported as errors.

```csv
customer_id,customer_email,customer_name,subject,description,status,assigned_to,tags,metadata_source,metadata_browser,metadata_device_type
C-1,chen@example.com,Chen Brown,Can't access my account,"I can't access my account after the password reset.",new,agent.lopez,vip;login,chat,Edge 131,mobile
```

### JSON

Any of: an array of ticket objects; an object `{"tickets": [ ... ]}`; or a single ticket object. Array items that are not objects are reported as record errors. `tags` is an array and `metadata` is a nested object.

```json
{"tickets": [{
  "customer_id": "C-2", "customer_email": "sam@example.com", "customer_name": "Sam Lee",
  "subject": "Invoice charged twice", "description": "I was charged twice for my March invoice.",
  "tags": ["billing"], "metadata": {"source": "email", "device_type": "desktop"}
}]}
```

### XML

Root `<tickets>` containing `<ticket>` elements (a lone root `<ticket>` also works). Element names are case-insensitive. Tags go in `<tags><tag>..</tag></tags>` (or `<tags>a;b</tags>`); metadata in `<metadata>` with `<source>`, `<browser>`, `<device_type>`.

```xml
<tickets>
  <ticket>
    <customer_id>C-3</customer_id>
    <customer_email>ana@example.com</customer_email>
    <customer_name>Ana Diaz</customer_name>
    <subject>App crashes on save</subject>
    <description>The app crashes every time I press save on a report.</description>
    <tags><tag>crash</tag><tag>reports</tag></tags>
    <metadata><source>web_form</source><browser>Firefox 133</browser><device_type>desktop</device_type></metadata>
  </ticket>
</tickets>
```

XML is parsed with `defusedxml`: DTDs and entity declarations (XXE, entity expansion) are rejected with `400` and a message like `Unsafe XML rejected (...)`.

## Errors

All errors are JSON. Validation errors:

```json
{
  "error": "Validation failed",
  "details": [
    {"field": "subject", "message": "String should have at most 200 characters"},
    {"field": "metadata.source", "message": "Input should be 'web_form', 'email', 'api', 'chat' or 'phone'"}
  ]
}
```

Other errors have only `error` (no `details`):

```json
{"error": "Ticket 5b0c1c9e-... not found"}
```

| Status | When |
|---|---|
| 400 | Request validation failed (body, query or path; note: **400, not 422**), unknown fields, or the import file is unreadable/unsupported/unsafe |
| 404 | Ticket not found (`GET`/`PUT`/`DELETE` `/tickets/{id}`, `auto-classify`, `classification-history`) |
| 413 | Import file larger than 5 MB |

`field` is the dotted location without the `body`/`query`/`path` prefix (e.g. `customer_email`, `metadata.source`, `limit`); it is `body` when the whole body is invalid.
