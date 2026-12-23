# Security Report — Bug 001

## Summary
- Scope: `src/orders.js`, `src/catalog.js`, `src/pricing.js` (changed files, read in full); `src/server.js` (entry point); `package.json`
- Open Findings: CRITICAL=0 HIGH=0 MEDIUM=2 LOW=2 INFO=3
- Verdict: PASS (no CRITICAL or HIGH findings are open)

Open Findings: CRITICAL=0 HIGH=0 MEDIUM=2 LOW=2 INFO=3

## Findings

### [MEDIUM] SEC-3 — No size limit on the request body in `readJson`
- Location: `src/server.js:16`
- Status: OPEN
- Evidence: `req.on('data', (c) => { data += c; });`. There is no byte cap and no timeout.
- Impact: Anyone without credentials can stream a very large body to `POST /cart/total`. This uses up memory and CPU (DoS). This code predates the fix, and the fix did not touch it.
- Remediation: Count the bytes received. If they go over a limit (for example 100 KB), call `req.destroy()` and reply 413. Also check that `Content-Type` is `application/json`.

### [MEDIUM] SEC-4 — Cart item quantity and type are not validated
- Location: `src/pricing.js:17`, `src/pricing.js:31`, `src/server.js:34`
- Status: OPEN
- Evidence: `const qty = Number(item.quantity);` accepts negative numbers, fractions, `NaN` and `Infinity`. `body.items || []` is not checked to be an array, so `{"items":"x"}` throws a TypeError.
- Impact: A negative quantity gives negative totals, which lets a caller manipulate prices. Malformed input causes errors.
- Remediation: Require `Array.isArray(items)` and a sensible cap on the number of items. Require each quantity to be an integer from 1 to a set maximum (`Number.isInteger(qty) && qty >= 1 && qty <= MAX_QTY`). Reject anything else with 400.

### [LOW] SEC-5 — Raw error messages are returned to clients
- Location: `src/server.js:42`
- Status: OPEN
- Evidence: `return send(res, 400, { error: err.message });`
- Impact: Internal exception text (JSON parse errors, TypeErrors) reaches the client. Every error becomes a 400, including server faults. No stack traces leak.
- Remediation: Return fixed messages for known validation errors, for example by using a custom `ValidationError` class. For anything else, log the error on the server and return a generic 500.

### [LOW] SEC-6 — Old admin token remains in git history
- Location: git history (commit `f1bee4f`, `src/orders.js`)
- Status: OPEN
- Evidence: The removed literal `'sup3r-s3cret-admin-token'` can still be read in history.
- Impact: The current code no longer accepts this token (it reads `process.env.ADMIN_TOKEN`). The risk is only that someone reuses the same value as the env secret.
- Remediation: Treat the token as compromised and never use it as `ADMIN_TOKEN`. Optionally rewrite history if the repository is public.

### [INFO] SEC-7 — Admin token comparison is done correctly
- Location: `src/orders.js:12-19`
- Status: OPEN (observation)
- Evidence: Both values are SHA-256 hashed to equal-length buffers and compared with `crypto.timingSafeEqual`. A missing or empty `ADMIN_TOKEN` and a non-string token both fail closed.
- Impact: Positive. Timing attacks are prevented, and the length-mismatch exception cannot occur.
- Remediation: None. Optionally log a startup warning when `ADMIN_TOKEN` is unset.

### [INFO] SEC-8 — Pagination input is limited at the low end, not the high end
- Location: `src/catalog.js:22-23`
- Status: OPEN (observation)
- Evidence: `Math.max(1, Math.floor(Number(size)) || 3)`. A huge `size` is accepted, but `slice` only returns the in-memory list, so the cost stays bounded.
- Impact: Negligible with today's 7-item static list. It becomes relevant if the backing store grows.
- Remediation: Add an upper limit, for example `Math.min(s, 100)`.

### [INFO] SEC-9 — No third-party dependencies
- Location: `package.json:1-15`
- Status: OPEN (observation)
- Evidence: There are no `dependencies` or `devDependencies`. Only Node built-ins are used (`node:http`, `crypto`).
- Impact: The supply-chain surface is minimal.
- Remediation: None.

## Resolved Issues (from bug-context)

### [CRITICAL] SEC-1 — Remote code execution through `filter` (`new Function` + `with`)
- Location: `src/orders.js:21-34`
- Status: RESOLVED-BY-FIX
- Evidence: The `new Function` call is gone. The input must now fully match the anchored whitelist `/^\s*(status|customer)\s*==\s*'([^']*)'\s*$/`. The field is limited to `status` or `customer`, and the value is compared with strict `===` against the record's own property. Anything that does not match throws, and `src/server.js:42` maps that to 400. The regex has no nested quantifiers, so ReDoS is not a concern. A prototype-key field is impossible because of the whitelist. No `eval`, `new Function`, `with` or `child_process` remains anywhere in scope.

### [HIGH] SEC-2 — Hardcoded admin token compared with loose `==`
- Location: `src/orders.js:12-19`
- Status: RESOLVED-BY-FIX
- Evidence: The constant `ADMIN_TOKEN` was removed and the secret is now read from `process.env.ADMIN_TOKEN`. The comparison is now constant-time (`timingSafeEqual` over SHA-256 digests) with strict type checks, and it fails closed when no secret is configured. The repository's non-context `.js` and `.md` files no longer contain the old token. The remaining history exposure is tracked as SEC-6 (LOW).

## Checklist Coverage
| # | Check | Result |
|---|-------|--------|
| 1 | Injection (`eval`, `new Function`, `with`, `child_process`, built queries) | None remain. SEC-1 resolved |
| 2 | Hardcoded secrets | None in source. SEC-2 resolved, history noted in SEC-6 |
| 3 | Insecure comparisons | Constant-time comparison confirmed (SEC-7) |
| 4 | Input validation / DoS | SEC-3 and SEC-4 open; SEC-8 is an observation |
| 5 | Unsafe dependencies | None (SEC-9) |
| 6 | XSS / CSRF / CORS | JSON-only responses with `Content-Type: application/json` and no CORS headers. The admin route uses a custom header, not cookies, so CSRF does not apply |
| 7 | Error leakage | Message text only, no stack traces (SEC-5) |

## References
- `context/bugs/001/bug-context.md`
- `context/bugs/001/fix-summary.md`
- `context/bugs/001/implementation-plan.md`
- OWASP Top 10 A03 (Injection), A07 (Identification & Authentication Failures), CWE-95, CWE-208, CWE-400, CWE-209
