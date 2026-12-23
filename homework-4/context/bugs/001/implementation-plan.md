# Implementation Plan — Bug 001

## Overview
Fix five defects that the research and verified-research located:

| ID | File | Fix |
|----|------|-----|
| BUG-1 | `src/catalog.js` `paginate` | 1-based offset `(p - 1) * s`, and clamp page and size to at least 1 |
| BUG-2 | `src/pricing.js` `roundMoney` | Move the parenthesis so the result is rounded to cents |
| BUG-3 | `src/pricing.js` `lineTotal` | Change `>` to `>=` |
| SEC-1 | `src/orders.js` `filterOrders` | Replace `new Function` with a whitelist regex parser; invalid input throws, which gives HTTP 400 |
| SEC-2 | `src/orders.js` `isAdmin` | Read `process.env.ADMIN_TOKEN` at call time, return false when it is unset, and compare SHA-256 digests with `crypto.timingSafeEqual` |

Constraints: no new dependencies (`crypto` is built into Node), and all exported names and signatures stay the same. `src/server.js` and `src/cli.js` do not change.

## Test Command
```bash
npm test
```

## Changes

### Step 1 — BUG-1: pagination offset
- **File:** `src/catalog.js`, function `paginate`, lines 22-24
- **Before:**
```js
  const p = Number(page) || 1;
  const s = Number(size) || 3;
  const start = p * s;
```
- **After:**
```js
  const p = Math.max(1, Math.floor(Number(page)) || 1);
  const s = Math.max(1, Math.floor(Number(size)) || 3);
  const start = (p - 1) * s;
```
- **Rationale:** Pages are documented as 1-based (line 19), but the offset was 0-based. With the fix, `page=1` starts at index 0. Clamping stops `page=0`, negative values and fractions from producing a negative or odd `slice` start. `null` and `NaN` still fall back to the defaults.

### Step 2 — BUG-2: rounding to cents
- **File:** `src/pricing.js`, function `roundMoney`, line 11
- **Before:**
```js
  return Math.round(value * 100 / 100);
```
- **After:**
```js
  return Math.round((value + Number.EPSILON) * 100) / 100;
```
- **Rationale:** The misplaced parenthesis made the function round to whole units. `Number.EPSILON` handles float edge cases such as `1.005`.

### Step 3 — BUG-3: bulk threshold is inclusive
- **File:** `src/pricing.js`, function `lineTotal`, line 19
- **Before:**
```js
  if (qty > BULK_THRESHOLD) {
```
- **After:**
```js
  if (qty >= BULK_THRESHOLD) {
```
- **Rationale:** The business rule is "10 or more units" (see the comment at line 5).

### Step 4 — SEC-2 (part a): import crypto, remove the hardcoded token
- **File:** `src/orders.js`, lines 1 and 10
- **Before (line 1):**
```js
'use strict';
```
- **After:**
```js
'use strict';

const crypto = require('crypto');
```
- **Before (line 10):**
```js
const ADMIN_TOKEN = 'sup3r-s3cret-admin-token';
```
- **After:** delete the line. Nothing replaces it; the token is read from the environment in Step 5.
- **Rationale:** The secret must not live in source.

### Step 5 — SEC-2 (part b): constant-time comparison against the env token
- **File:** `src/orders.js`, function `isAdmin`, lines 12-14
- **Before:**
```js
function isAdmin(token) {
  return token == ADMIN_TOKEN;
}
```
- **After:**
```js
function isAdmin(token) {
  const expected = process.env.ADMIN_TOKEN;
  if (typeof expected !== 'string' || expected.length === 0) return false;
  if (typeof token !== 'string') return false;
  const a = crypto.createHash('sha256').update(token).digest();
  const b = crypto.createHash('sha256').update(expected).digest();
  return crypto.timingSafeEqual(a, b);
}
```
- **Rationale:** Admin access is disabled when `ADMIN_TOKEN` is unset or empty. A missing or array header is rejected by the type check. Comparing fixed-length SHA-256 digests means `timingSafeEqual` can never throw a `RangeError`. If it did, the server's catch block would return 400 instead of 401 (see verified-research). The token is read at call time so tests can set it.

### Step 6 — SEC-1: whitelisted filter parser
- **File:** `src/orders.js`, function `filterOrders`, lines 16-23
- **Before:**
```js
/**
 * Filter orders with a simple expression, e.g. "status == 'paid'".
 */
function filterOrders(expression) {
  if (!expression) return ORDERS;
  const predicate = new Function('order', `with (order) { return (${expression}); }`);
  return ORDERS.filter((o) => predicate(o));
}
```
- **After:**
```js
const FILTER_PATTERN = /^\s*(status|customer)\s*==\s*'([^']*)'\s*$/;

/**
 * Filter orders with a simple expression, e.g. "status == 'paid'".
 * Only `<field> == '<value>'` is supported, where field is status or customer.
 * Any other input throws, and the server maps the error to HTTP 400.
 */
function filterOrders(expression) {
  if (!expression) return ORDERS;
  const match = FILTER_PATTERN.exec(String(expression));
  if (!match) throw new Error('Invalid filter');
  const [, field, value] = match;
  return ORDERS.filter((o) => o[field] === value);
}
```
- **Rationale:** No code is evaluated, so the RCE is gone. The field must come from a fixed list, so prototype keys such as `constructor` cannot be used. `src/server.js:41-43` already turns thrown errors into 400, so the server needs no change.

### Step 7 — Tests (regression coverage)
- **File:** new file `tests/bugfix-001.test.js`. It uses `node:test` and `node:assert/strict`, so no new dependencies are needed. Cases:
  - `paginate(PRODUCTS, 1, 3)` returns Keyboard, Mouse and Monitor. Page 3 returns `[Desk Lamp]`. Page 0 and page -1 return page 1.
  - `roundMoney(49.99) === 49.99`. `calculateTotal([{productId:1,quantity:1}]).total === 49.99`. `calculateTotal([{productId:2,quantity:1}],'SAVE10')` gives subtotal 19.95, discount 2.00 (rounded from 1.995) and total 17.96 (rounded from 17.955).
    - Note: float rounding makes the exact discount and total values fragile. Assert `discount === roundMoney(1.995)` and `total === roundMoney(19.95 - 1.995)`, or use a safe case: Keyboard with SAVE10 gives discount 5 and total 44.99.
  - With Keyboard: 9 units have no discount (449.91), 10 units are discounted (474.91 = round(499.9 * 0.95)), and 11 units are discounted.
  - `filterOrders("status == 'paid'")` returns ids [101, 103], and `filterOrders("customer == 'bob'")` returns [102]. `filterOrders('process.exit()')`, `"status == 'paid' || true"` and `"constructor == 'x'"` all throw. `filterOrders(null)` returns all orders.
  - `isAdmin`: with `ADMIN_TOKEN` unset, it returns false for every input. With `process.env.ADMIN_TOKEN='test-token'`, it returns true for `'test-token'` and false for `'wrong'`, `undefined`, `'test-tokenX'` and `['test-token']`. Restore the env var afterwards.

## Order of Application
1. Step 1 (catalog.js)
2. Steps 2 and 3 (pricing.js)
3. Steps 4 and 5, then Step 6 (orders.js). Apply Step 4 before Step 5 so that `crypto` is defined and `ADMIN_TOKEN` is no longer referenced.
4. Step 7 (tests), then run `npm test`.

## Risks
- **Admin endpoint is disabled by default.** Without `ADMIN_TOKEN` set, `/admin/orders` always returns 401. This is intended, but the README, HOWTORUN and the repro command in bug-context still use the old token, so they need `ADMIN_TOKEN=... npm start`.
- **The old leaked token stays in git history.** Treat it as compromised and do not reuse it as the env value.
- **Filter syntax is narrower.** Anything other than `field == 'value'` (for example `&&` or double quotes) now returns 400. This matches the expected behaviour.
- **Money values change.** API consumers will now see fractional totals. This is the intended fix.
- **Pagination clamping.** `page=0` and negative pages now return page 1 instead of a broken slice. Fractional pages are floored.
- Baseline tests (Monitor 189, health, findProduct) are unaffected.

## Verification
```bash
npm test                                   # all tests pass (baseline + bugfix-001)

ADMIN_TOKEN=local-test-token npm start     # in another terminal

curl -s 'http://localhost:3000/products?page=1&size=3'
# expected: items Keyboard, Mouse, Monitor; "page":1
curl -s 'http://localhost:3000/products?page=3&size=3'
# expected: items [Desk Lamp]

node src/cli.js 1:1        # expected: total 49.99
node src/cli.js 2:1        # expected: total 19.95
node src/cli.js 2:10       # expected: bulk discount applied, subtotal ≈ 189.52/189.53 (199.5 * 0.95 = 189.525; the last cent depends on float representation, not 199.5)

curl -s -o /dev/null -w '%{http_code}\n' -H 'x-admin-token: local-test-token' \
  "http://localhost:3000/admin/orders?filter=process.version"
# expected: 400
curl -s -H 'x-admin-token: local-test-token' \
  "http://localhost:3000/admin/orders?filter=status%20%3D%3D%20'paid'"
# expected: orders 101 and 103 only
curl -s -o /dev/null -w '%{http_code}\n' -H 'x-admin-token: sup3r-s3cret-admin-token' \
  'http://localhost:3000/admin/orders'
# expected: 401 (old hardcoded token rejected)
curl -s -o /dev/null -w '%{http_code}\n' 'http://localhost:3000/admin/orders'
# expected: 401 (no header)
# Restart without ADMIN_TOKEN set: every /admin/orders request returns 401
```
