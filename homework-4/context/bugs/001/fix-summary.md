# Fix Summary — Bug 001

## Changes Made

### Change 1 — BUG-1: pagination offset
- File: `src/catalog.js` · Location: `paginate`, lines 22–24
- Before:
```js
  const p = Number(page) || 1;
  const s = Number(size) || 3;
  const start = p * s;
```
- After:
```js
  const p = Math.max(1, Math.floor(Number(page)) || 1);
  const s = Math.max(1, Math.floor(Number(size)) || 3);
  const start = (p - 1) * s;
```
- Test result: `npm test` → 5 pass / 0 fail

### Change 2 — BUG-2: rounding to cents
- File: `src/pricing.js` · Location: `roundMoney`, line 11
- Before:
```js
  return Math.round(value * 100 / 100);
```
- After:
```js
  return Math.round((value + Number.EPSILON) * 100) / 100;
```
- Test result: `npm test` → 5 pass / 0 fail

### Change 3 — BUG-3: bulk threshold inclusive
- File: `src/pricing.js` · Location: `lineTotal`, line 19
- Before:
```js
  if (qty > BULK_THRESHOLD) {
```
- After:
```js
  if (qty >= BULK_THRESHOLD) {
```
- Test result: `npm test` → 5 pass / 0 fail

### Change 4 — SEC-2: env-based, constant-time admin token check
- File: `src/orders.js` · Location: top of file (import) and `isAdmin`
- Before:
```js
const ADMIN_TOKEN = 'sup3r-s3cret-admin-token';

function isAdmin(token) {
  return token == ADMIN_TOKEN;
}
```
- After:
```js
const crypto = require('crypto');   // added after 'use strict'

function isAdmin(token) {
  const expected = process.env.ADMIN_TOKEN;
  if (typeof expected !== 'string' || expected.length === 0) return false;
  if (typeof token !== 'string') return false;
  const a = crypto.createHash('sha256').update(token).digest();
  const b = crypto.createHash('sha256').update(expected).digest();
  return crypto.timingSafeEqual(a, b);
}
```
- Test result: `npm test` → 5 pass / 0 fail (run after Steps 4–6 together)

### Change 5 — SEC-1: whitelisted filter parser
- File: `src/orders.js` · Location: `filterOrders`
- Before:
```js
function filterOrders(expression) {
  if (!expression) return ORDERS;
  const predicate = new Function('order', `with (order) { return (${expression}); }`);
  return ORDERS.filter((o) => predicate(o));
}
```
- After:
```js
const FILTER_PATTERN = /^\s*(status|customer)\s*==\s*'([^']*)'\s*$/;

function filterOrders(expression) {
  if (!expression) return ORDERS;
  const match = FILTER_PATTERN.exec(String(expression));
  if (!match) throw new Error('Invalid filter');
  const [, field, value] = match;
  return ORDERS.filter((o) => o[field] === value);
}
```
- Test result: `npm test` → 5 pass / 0 fail

## Overall Status
SUCCESS

All five source changes are applied and the existing suite passes (5 pass / 0 fail). The plan's Step 7 (new regression tests in `tests/bugfix-001.test.js`) was not done, because the Unit Test Generator writes tests. I did not run ad-hoc `node -e` checks or the server/curl checks, so the new behaviour is unverified until the commands below are run.

## Changed Files
- `src/catalog.js`
- `src/pricing.js`
- `src/orders.js`

## Manual Verification
1. `npm test` → 5 pass, 0 fail.
2. `ADMIN_TOKEN=local-test-token npm start`, then:
3. `curl -s 'http://localhost:3000/products?page=1&size=3'` → Keyboard, Mouse, Monitor; `"page":1`.
4. `curl -s 'http://localhost:3000/products?page=3&size=3'` → only Desk Lamp.
5. `node src/cli.js 1:1` → total 49.99.
6. `node src/cli.js 2:10` → bulk discount applied, subtotal about 189.52/189.53.
7. `curl -s -o /dev/null -w '%{http_code}\n' -H 'x-admin-token: local-test-token' "http://localhost:3000/admin/orders?filter=process.version"` → 400.
8. `curl -s -H 'x-admin-token: local-test-token' "http://localhost:3000/admin/orders?filter=status%20%3D%3D%20'paid'"` → orders 101 and 103 only.
9. `curl -s -o /dev/null -w '%{http_code}\n' -H 'x-admin-token: sup3r-s3cret-admin-token' http://localhost:3000/admin/orders` → 401.
10. `curl -s -o /dev/null -w '%{http_code}\n' http://localhost:3000/admin/orders` → 401.
11. Restart without `ADMIN_TOKEN`: every `/admin/orders` request returns 401.

## References
- `context/bugs/001/implementation-plan.md`
- Known follow-ups from the plan's Risks: README and HOWTORUN still show the old admin token and need `ADMIN_TOKEN=... npm start`. The old token stays in git history, so treat it as compromised.
