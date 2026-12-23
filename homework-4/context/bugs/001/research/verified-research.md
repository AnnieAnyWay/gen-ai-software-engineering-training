# Verified Research — Bug 001
## Verification Summary
- Result: PASS
- Research Quality: EXCELLENT (12/12)
- Claims checked: 22, verified: 22, minor drift: 0, incorrect: 0

Every `file:line` reference was opened and the quoted snippets were compared character by character against the source, ignoring leading whitespace. All five defects in `bug-context.md` are located, and each has a correct root cause and a workable fix direction.

## Verified Claims
| # | Claim | Reference | Status | Notes |
|---|-------|-----------|--------|-------|
| 1 | `paginate` spans lines 21-31 | `src/catalog.js:21-31` | ✅ verified | |
| 2 | Defect `const start = p * s;` | `src/catalog.js:24` | ✅ verified | Verbatim |
| 3 | Pages documented as 1-based | `src/catalog.js:19` | ✅ verified | "Pages are 1-based: page=1 is the first page." |
| 4 | page=1,size=3 starts at index 3; page 3 of 7 items starts at 9 and is empty | `src/catalog.js:4-12,24,29` | ✅ verified | There are 7 products, so `slice(9,12)` returns `[]` |
| 5 | `Number(page) \|\| 1` lets negative values through | `src/catalog.js:22` | ✅ verified | `-1` is truthy |
| 6 | `roundMoney` spans lines 10-12 | `src/pricing.js:10-12` | ✅ verified | |
| 7 | Defect `return Math.round(value * 100 / 100);` | `src/pricing.js:11` | ✅ verified | Verbatim |
| 8 | `roundMoney` applied to subtotal, discount and total | `src/pricing.js:35-37` | ✅ verified | All 3 snippet lines are verbatim |
| 9 | `BULK_THRESHOLD = 10` with the comment "10 or more units" | `src/pricing.js:5` | ✅ verified | |
| 10 | `lineTotal` spans lines 14-23 | `src/pricing.js:14-23` | ✅ verified | |
| 11 | Defect `if (qty > BULK_THRESHOLD) {` | `src/pricing.js:19` | ✅ verified | Verbatim |
| 12 | `filterOrders` spans lines 19-23 | `src/orders.js:19-23` | ✅ verified | |
| 13 | Defect `new Function(... with (order) ...)` | `src/orders.js:21` | ✅ verified | Verbatim |
| 14 | `if (!expression)` handles a missing filter (null) | `src/orders.js:20` | ✅ verified | |
| 15 | Caller `filterOrders(url.searchParams.get('filter'))` | `src/server.js:38` | ✅ verified | Verbatim |
| 16 | Thrown errors are mapped to HTTP 400 | `src/server.js:41-43` | ✅ verified | `catch (err) { return send(res, 400, ...) }` |
| 17 | Hardcoded `ADMIN_TOKEN` | `src/orders.js:10` | ✅ verified | Verbatim |
| 18 | `isAdmin` spans lines 12-14; `return token == ADMIN_TOKEN;` | `src/orders.js:12-14,13` | ✅ verified | Verbatim |
| 19 | `isAdmin` caller | `src/server.js:37` | ✅ verified | Returns 401 when `isAdmin` returns false |
| 20 | Admin route block | `src/server.js:36-39` | ✅ verified | |
| 21 | CLI uses `calculateTotal` | `src/cli.js:4-12` | ✅ verified | |
| 22 | Baseline has 5 tests, including Monitor 189, which hides BUG-2 | `tests/baseline.test.js:10-39` | ✅ verified | 5 `test(...)` calls; the descriptions match |

## Discrepancies Found
None. There are no incorrect references or snippets. Two non-blocking notes for the planner:
- For BUG-1, `page=0` also falls back to `1` through `|| 1`. Clamping with `Math.max(1, ...)` covers both 0 and negative values, as the research suggests.
- For SEC-2, the server's `catch` block (`src/server.js:41-43`) would turn a `RangeError` from `timingSafeEqual` into a 400 instead of a 401. The research's advice to check lengths first or compare SHA-256 digests avoids this, and the planner should follow it.

## Research Quality Assessment
| Dimension | Score | Reasoning |
|-----------|-------|-----------|
| Reference accuracy | 3 | All 22 refs point to the exact lines |
| Snippet fidelity | 3 | Every quoted snippet matches verbatim |
| Coverage | 3 | BUG-1, BUG-2, BUG-3, SEC-1 and SEC-2 are all located with root cause |
| Root-cause reasoning | 3 | Precise explanations: misplaced parenthesis, 0-based offset, `>` vs `>=`, `new Function`/`with` RCE, hardcoded and loose `==` comparison. The fix directions match the expected behaviour (whitelisted filter regex, `ADMIN_TOKEN` env var, `timingSafeEqual`, disabled when unset) |
| **Total** | **12/12** | **EXCELLENT**: the planner can use it as-is |

## References
- `context/bugs/001/bug-context.md`
- `context/bugs/001/research/codebase-research.md`
- `src/catalog.js`, `src/pricing.js`, `src/orders.js`, `src/server.js`, `src/cli.js`
- `tests/baseline.test.js`
