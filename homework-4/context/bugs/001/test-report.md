# Test Report — Bug 001

## Summary
- Test files generated: `tests/catalog.generated.test.js`, `tests/pricing.generated.test.js`, `tests/orders.generated.test.js`
- Result: 40 tests (5 baseline + 35 generated), 40 pass, 0 fail · ~87 ms total (second run, `--test-concurrency=4`: ~74 ms)
- `src/` and `tests/baseline.test.js` were not modified.

## Tests Generated
| Test name | File | Covers (bug id / function) |
|-----------|------|----------------------------|
| BUG-1: paginate page 1 returns the first items | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate page 2 returns the next slice | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate last partial page returns remaining item | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate page beyond the end is empty | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate defaults to page 1 size 3 | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate clamps page 0 and negative page to 1 | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate treats non-numeric page/size as defaults | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate floors fractional values and clamps size to >= 1 | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-1: paginate accepts numeric strings (query params) | catalog.generated.test.js | BUG-1 / `paginate` |
| BUG-2: roundMoney rounds half-cent values up to cents | pricing.generated.test.js | BUG-2 / `roundMoney` |
| BUG-2: roundMoney keeps fractional cents instead of rounding to integer | pricing.generated.test.js | BUG-2 / `roundMoney` |
| BUG-2: roundMoney handles whole numbers and zero | pricing.generated.test.js | BUG-2 / `roundMoney` |
| BUG-2: calculateTotal keeps cents for a single non-integer price | pricing.generated.test.js | BUG-2 / `calculateTotal` |
| BUG-2: calculateTotal applies coupon with cent precision | pricing.generated.test.js | BUG-2 / `calculateTotal` |
| BUG-3: BULK_THRESHOLD is 10 | pricing.generated.test.js | BUG-3 / constant |
| BUG-3: lineTotal quantity 9 has no bulk discount | pricing.generated.test.js | BUG-3 / `lineTotal` |
| BUG-3: lineTotal quantity 10 (boundary) gets 5% bulk discount | pricing.generated.test.js | BUG-3 / `lineTotal` |
| BUG-3: lineTotal quantity 11 gets 5% bulk discount | pricing.generated.test.js | BUG-3 / `lineTotal` |
| BUG-3: calculateTotal quantity 10 applies discount end-to-end | pricing.generated.test.js | BUG-3 / `calculateTotal` |
| BUG-3: lineTotal unknown product throws | pricing.generated.test.js | BUG-3 / `lineTotal` |
| SEC-2: isAdmin accepts the token configured in env | orders.generated.test.js | SEC-2 / `isAdmin` |
| SEC-2: isAdmin rejects a wrong token | orders.generated.test.js | SEC-2 / `isAdmin` |
| SEC-2: isAdmin rejects the old hardcoded token | orders.generated.test.js | SEC-2 / `isAdmin` |
| SEC-2: isAdmin rejects the old hardcoded token when env is unset | orders.generated.test.js | SEC-2 / `isAdmin` |
| SEC-2: isAdmin denies everything when ADMIN_TOKEN is unset | orders.generated.test.js | SEC-2 / `isAdmin` |
| SEC-2: isAdmin denies empty token when ADMIN_TOKEN is empty | orders.generated.test.js | SEC-2 / `isAdmin` |
| SEC-2: isAdmin rejects non-string tokens (loose-equality bypass) | orders.generated.test.js | SEC-2 / `isAdmin` |
| SEC-1: filterOrders without expression returns all orders | orders.generated.test.js | SEC-1 / `filterOrders` |
| SEC-1: filterOrders by status | orders.generated.test.js | SEC-1 / `filterOrders` |
| SEC-1: filterOrders by customer, tolerating whitespace | orders.generated.test.js | SEC-1 / `filterOrders` |
| SEC-1: filterOrders with no match returns empty list | orders.generated.test.js | SEC-1 / `filterOrders` |
| SEC-1: filterOrders rejects code-execution payloads | orders.generated.test.js | SEC-1 / `filterOrders` |
| SEC-1: filterOrders rejects unsupported fields and operators | orders.generated.test.js | SEC-1 / `filterOrders` |
| SEC-1: filterOrders rejects quote-breakout injection in value | orders.generated.test.js | SEC-1 / `filterOrders` |
| SEC-1: filterOrders coerces non-string input and rejects it | orders.generated.test.js | SEC-1 / `filterOrders` |

## FIRST Compliance
| Principle | Evidence | ✅/❌ |
|-----------|----------|------|
| F — Fast | Whole suite ~74–87 ms; the slowest generated test took ~2 ms (the first `isAdmin` test, which includes the crypto module's first use). No sleeps or network. | ✅ |
| I — Independent | Passes under `node --test --test-concurrency=4 tests/*.test.js` and under `npm test`. Each test builds its own inputs. The `ADMIN_TOKEN` env var is set and restored in `try/finally` by `withToken`. | ✅ |
| R — Repeatable | Suite run three times (`npm test` plus two concurrent runs) with identical 40/40 results. No clock, random values or external services. | ✅ |
| S — Self-validating | Every test has explicit `assert.*` calls with exact expected values. | ✅ |
| T — Timely | Every test name starts with BUG-1, BUG-2, BUG-3, SEC-1 or SEC-2 and maps to a function listed under Changed Files in `fix-summary.md`. | ✅ |

## Test Run Output
```
✔ BUG-1: paginate page beyond the end is empty (0.058458ms)
✔ BUG-1: paginate defaults to page 1 size 3 (0.06425ms)
...
✔ SEC-2: isAdmin rejects non-string tokens (loose-equality bypass) (0.078208ms)
✔ SEC-1: filterOrders rejects code-execution payloads (0.252208ms)
...
✔ BUG-2: roundMoney rounds half-cent values up to cents (0.52625ms)
✔ BUG-3: lineTotal quantity 10 (boundary) gets 5% bulk discount (0.067916ms)
ℹ tests 40
ℹ suites 0
ℹ pass 40
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 87.363
```

## Defects Found
None. All 40 tests pass against the fixed `src/`.

Gaps in coverage:
- The HTTP layer (`src/server.js`) is not covered. The 400 response for an invalid filter and the 401 response for a bad token are unit-tested only at the `filterOrders` and `isAdmin` level. Neither the server nor `src/cli.js` is listed in the changed files.
- The timing-safe behaviour of `isAdmin` is not tested, because a timing assertion would break the Repeatable principle. Only its accept/reject outcomes are tested.
- I did not run the manual curl/CLI checks from `fix-summary.md`.

## References
- `context/bugs/001/fix-summary.md`
- `context/bugs/001/implementation-plan.md`
- `tests/baseline.test.js` (framework conventions)
- `skills/unit-tests-FIRST.md`
