---
name: unit-tests-FIRST
description: FIRST principles for unit tests. Used by the Unit Test Generator; each generated test must satisfy all five.
---

# Skill: FIRST Unit Tests

| Letter | Principle | Concrete rules for this project (Node `node:test`) |
|--------|-----------|----------------------------------------------------|
| **F** | **Fast** | Each test < 100 ms. Call functions directly; no sleeps, no real network except an in-process server on port `0`. |
| **I** | **Independent** | No shared mutable state between tests, no order dependence. Each test builds its own inputs; servers/env vars are set up and torn down inside the test (`try/finally`). |
| **R** | **Repeatable** | Same result on any machine/time: no `Date.now()`/random assertions, no external services, ephemeral ports only, env vars restored afterwards. |
| **S** | **Self-validating** | Every test has explicit `assert.*` calls with exact expected values; no `console.log` inspection; pass/fail is binary. |
| **T** | **Timely** | Written for the code that was just changed (from `fix-summary.md`) — each test names the bug ID it guards (e.g. `BUG-2: ...`) so it acts as a regression test. |

## Checklist (put it in test-report.md, one row per principle, with evidence)

- [ ] F — total suite duration reported, slowest test < 100 ms
- [ ] I — tests pass with `node --test --test-concurrency=4` and when run alone
- [ ] R — suite run twice, identical results
- [ ] S — every test contains ≥ 1 assertion
- [ ] T — every test maps to a changed function / bug ID

## Test design guidance
- Cover: happy path, the exact boundary that was broken (e.g. quantity 9/10/11), and an invalid/malicious input for security fixes.
- Naming: `"<BUG-ID>: <unit> <behaviour>"`.
- One behaviour per test. Prefer `assert.deepStrictEqual` for objects.
- Place new tests in `tests/<module>.generated.test.js`. Do not modify `tests/baseline.test.js`.
