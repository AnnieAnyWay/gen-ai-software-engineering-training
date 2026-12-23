# Codebase Research — Bug 001

## Summary

Five seeded defects in the Node.js order service, all with clear single-location root causes:

- BUG-1: `paginate` uses a 0-based offset (`p * s`) for 1-based pages.
- BUG-2: `roundMoney` divides by 100 right after multiplying, so it rounds to whole units.
- BUG-3: bulk discount check uses `>` instead of `>=`.
- SEC-1: `filterOrders` builds a `new Function` with `with(order)` from user input (RCE).
- SEC-2: admin token is hardcoded and compared with `==`.

## Findings

### BUG-1 — Pagination off by one page

**Location:** `src/catalog.js:24` (function `paginate`, lines 21-31)

```js
  const start = p * s;
```

**Root cause:** Pages are documented as 1-based (`src/catalog.js:19`), but the start offset is `p * s`. Page 1 with size 3 gives start=3 (the 4th product). The last page (page 3 of 7 items) starts at 9, which is past the end, so it is empty.

**Fix direction:** `const start = (p - 1) * s;`. Consider clamping `p` and `s` to >= 1, because `Number(page) || 1` lets negative values through (e.g. `page=-1`).

### BUG-2 — Money rounded to whole units

**Location:** `src/pricing.js:11` (function `roundMoney`, lines 10-12)

```js
  return Math.round(value * 100 / 100);
```

**Root cause:** `value * 100 / 100` is just `value`, so `Math.round` rounds to an integer. 49.99 becomes 50 and 19.95 becomes 20. `roundMoney` is used for subtotal, discount and total (`src/pricing.js:35-37`), so coupon discounts are also rounded to whole units.

```js
    subtotal: roundMoney(subtotal),
    discount: roundMoney(discount),
    total: roundMoney(subtotal - discount),
```

**Fix direction:** `Math.round(value * 100) / 100` (the parenthesis is misplaced). Optionally use `Math.round((value + Number.EPSILON) * 100) / 100` for floating-point edge cases.

### BUG-3 — Bulk discount threshold off by one

**Location:** `src/pricing.js:19` (function `lineTotal`, lines 14-23)

```js
  if (qty > BULK_THRESHOLD) {
```

**Root cause:** `BULK_THRESHOLD` is 10 (`src/pricing.js:5`, comment "10 or more units"), but the comparison is strict `>`, so exactly 10 units gets no discount.

**Fix direction:** change to `qty >= BULK_THRESHOLD`.

### SEC-1 — Arbitrary code execution via `filter`

**Location:** `src/orders.js:21` (function `filterOrders`, lines 19-23). It is reached from `src/server.js:38`.

```js
  const predicate = new Function('order', `with (order) { return (${expression}); }`);
```

Caller:

```js
      return send(res, 200, filterOrders(url.searchParams.get('filter')));
```

**Root cause:** The user-supplied query string is interpolated into the source of a `new Function` and executed, which is remote code execution (e.g. `process.exit()`, `process.version`). It is only reachable with the admin token, but SEC-2 makes that token trivially known.

**Fix direction:** Remove `new Function`. Parse only `^\s*(status|customer)\s*==\s*'([^']*)'\s*$` (a whitelist of fields) and filter with strict equality. Throw an error on any other input. `server.js` already maps thrown errors to HTTP 400 (`src/server.js:41-43`), so invalid filters would return 400 with no handler change. Empty or missing filter keeps returning all orders. Note that `url.searchParams.get` returns `null` when absent, which is handled by `if (!expression)`.

### SEC-2 — Hardcoded admin token with loose comparison

**Location:** `src/orders.js:10` and `src/orders.js:13` (function `isAdmin`, lines 12-14). The caller is `src/server.js:37`.

```js
const ADMIN_TOKEN = 'sup3r-s3cret-admin-token';
```

```js
  return token == ADMIN_TOKEN;
```

**Root cause:** The secret is committed in source. Comparison with `==` is not constant-time (timing side channel) and is loosely typed. `token` may also be `undefined` when the header is missing.

**Fix direction:** Read `process.env.ADMIN_TOKEN` at call time. If it is unset or empty, return `false` (the server then returns 401). Check that `token` is a string. Compare with `crypto.timingSafeEqual` on equal-length `Buffer`s. Since `timingSafeEqual` throws on length mismatch, check lengths first, or hash both values with SHA-256 and compare the digests. Keep the `isAdmin(token)` signature. The bug-context repro text contains the old token, so docs and tests should use an env var set in the test.

## Affected Files

| File | Lines | Defect |
|------|-------|--------|
| `src/catalog.js` | 21-31 (defect at 24) | BUG-1 |
| `src/pricing.js` | 10-12 (defect at 11) | BUG-2 |
| `src/pricing.js` | 14-23 (defect at 19) | BUG-3 |
| `src/orders.js` | 19-23 (defect at 21) | SEC-1 |
| `src/orders.js` | 10-14 (defects at 10 and 13) | SEC-2 |
| `src/server.js` | 36-39 | Caller of SEC-1/SEC-2; no change expected |
| `src/cli.js` | 4-12 | Uses `calculateTotal`; shows BUG-2/BUG-3 via CLI; no change expected |

## Existing Test Coverage

`tests/baseline.test.js` has 5 tests:

- `findProduct` returns a product by id and `null` for an unknown id.
- `calculateTotal` throws on an unknown product.
- `calculateTotal` with a whole-number price (Monitor 189) and no coupon. This hides BUG-2 because 189 is an integer.
- Catalog is non-empty.
- `GET /health` returns ok.

**Gaps:**
- No pagination tests (BUG-1) and no `/products` endpoint test.
- No tests with fractional prices or coupons (BUG-2). No `roundMoney` unit test.
- No tests at the quantity 9/10/11 boundary (BUG-3).
- No tests for `/admin/orders`, `filterOrders` or `isAdmin` (SEC-1, SEC-2): missing token, wrong token, unset `ADMIN_TOKEN`, invalid filter returning 400, injection payloads, and valid `status == 'paid'` / `customer == 'bob'` filters.
- No `/cart/total` endpoint tests.

## References

- `context/bugs/001/bug-context.md` — defect list, reproduction steps, expected behaviour, constraints (no new dependencies, keep signatures, `npm test` with `node:test`).
- Source files: `src/catalog.js`, `src/pricing.js`, `src/orders.js`, `src/server.js`, `src/cli.js`.
- Tests: `tests/baseline.test.js`.
- Node.js docs: `crypto.timingSafeEqual` (throws `RangeError` if buffer lengths differ).
