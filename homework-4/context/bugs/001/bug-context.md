# Bug 001 — Order Service: pricing, paging and admin-endpoint defects

**Reported by:** QA + security review backlog · **Component:** `src/` (Node.js order service) · **Priority:** High

## Seeded defects (intentional, for the pipeline to find and fix)

| # | Type | Symptom reported by users / QA |
|---|------|--------------------------------|
| BUG-1 | Functional | `GET /products?page=1&size=3` does **not** return the first three products (Keyboard, Mouse, Monitor). Page 1 starts at the 4th product and the last page is empty. |
| BUG-2 | Functional | Cart totals lose their cents: one Keyboard (49.99) is returned as `50`, a Mouse (19.95) as `20`. Coupon discounts are also rounded to whole currency units. |
| BUG-3 | Functional | Business rule: "**10 or more** units of a single product get a 5% bulk discount". Ordering exactly 10 units gets no discount. |
| SEC-1 | Security | `GET /admin/orders?filter=...` evaluates the `filter` query string as JavaScript — remote code execution (e.g. `filter=process.exit()`). |
| SEC-2 | Security | Admin token is hardcoded in source and compared with loose, non-constant-time equality. |

## Reproduction

```bash
npm start
curl 'http://localhost:3000/products?page=1&size=3'                  # BUG-1
node src/cli.js 1:1                                                   # BUG-2 -> total 50
node src/cli.js 2:10                                                  # BUG-3 -> no bulk discount
curl -H 'x-admin-token: sup3r-s3cret-admin-token' \
  "http://localhost:3000/admin/orders?filter=process.version"        # SEC-1 (code runs)
```

## Expected behaviour
- Pages are **1-based**; `page=1` returns the first `size` items.
- Money is rounded to **2 decimal places** (cents) — `49.99` stays `49.99`.
- Bulk discount applies when `quantity >= 10`.
- `filter` supports only a safe, whitelisted syntax: `<field> == '<value>'` (fields: `status`, `customer`) — no code evaluation; invalid filters return HTTP 400.
- Admin token is read from the `ADMIN_TOKEN` environment variable and compared with `crypto.timingSafeEqual`; if unset, admin endpoints are disabled (401).

## Constraints
- No new runtime dependencies. Keep the public function signatures in `src/` unchanged.
- Test command: `npm test` (Node built-in `node:test`).
