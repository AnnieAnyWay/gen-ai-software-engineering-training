---
name: security-severity-rubric
description: CVSS-lite rubric for rating findings CRITICAL/HIGH/MEDIUM/LOW/INFO. Used by the Security Verifier.
---

# Skill: Security Severity Rubric

## Rating
| Severity | Criteria (any one) | Examples |
|----------|--------------------|----------|
| **CRITICAL** | Remote code execution, auth bypass reachable without credentials, secret that grants admin access exposed publicly | `eval`/`new Function` on request input |
| **HIGH** | Exploitable with low-privilege/known credential, injection behind auth, hardcoded production secret | Hardcoded admin token |
| **MEDIUM** | Needs specific conditions; timing attacks; missing input validation leading to errors/DoS | `==` token compare, unbounded `size` param |
| **LOW** | Defense-in-depth gaps, verbose errors | Error message leaks internals |
| **INFO** | Observations, good practices confirmed | Uses `timingSafeEqual` correctly |

## Checklist to scan (OWASP-oriented)
1. Injection: `eval`, `new Function`, `with`, `child_process`, template-built queries
2. Hardcoded secrets / credentials / tokens
3. Insecure comparisons (`==`, non-constant-time for secrets)
4. Missing input validation / type coercion / unbounded sizes (DoS)
5. Unsafe dependencies (`package.json`)
6. XSS / CSRF / CORS where HTTP responses are rendered by browsers
7. Error handling leaking stack traces

## Finding format
```
### [SEVERITY] <ID> — <title>
- Location: `path:line`
- Status: OPEN | RESOLVED-BY-FIX
- Evidence: <snippet>
- Impact: ...
- Remediation: ...
```

## Machine-readable gate line (required, in the summary)
```
Open Findings: CRITICAL=<n> HIGH=<n> MEDIUM=<n> LOW=<n> INFO=<n>
```
Count only `Status: OPEN` findings.
