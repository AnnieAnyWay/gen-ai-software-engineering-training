---
name: research-quality-measurement
description: Rubric for scoring the quality of bug research (codebase-research.md). Used by the Research Verifier to assign a Research Quality level.
---

# Skill: Research Quality Measurement

Use this skill to grade a bug-research document after verifying it against the real source.

## 1. Measure four dimensions (score each 0–3)

| Dimension | 3 | 2 | 1 | 0 |
|-----------|---|---|---|---|
| **Reference accuracy** — file:line refs point to the right code | 100% correct | ≥ 90% (off-by-1–2 lines only) | 70–89% | < 70% or missing |
| **Snippet fidelity** — quoted code matches source verbatim | all match | cosmetic diffs only (whitespace) | some paraphrased/wrong | fabricated |
| **Coverage** — every defect in bug-context is located with root cause | all | all but 1 minor | ≥ half | < half |
| **Root-cause reasoning** — explains *why* code is wrong + expected fix direction | precise & correct | mostly correct | vague | wrong/absent |

**Total = sum (0–12).**

## 2. Map the total to a level

| Level | Total | Meaning | Gate |
|-------|-------|---------|------|
| `EXCELLENT` | 11–12 | Planner can use as-is | PASS |
| `GOOD` | 9–10 | Minor fixes noted in Discrepancies | PASS |
| `ACCEPTABLE` | 7–8 | Usable, planner must read discrepancies | PASS |
| `POOR` | 4–6 | Re-research required | FAIL |
| `UNRELIABLE` | 0–3 | Discard | FAIL |

Hard rule: any **fabricated** reference or snippet (code that doesn't exist) caps the level at `POOR`.

## 3. Required output line (machine-readable, the pipeline gate parses it)

Write exactly one line in the Verification Summary:

```
Research Quality: <LEVEL> (<total>/12)
```

e.g. `Research Quality: GOOD (10/12)`.

## 4. How to verify
1. For each claim, open the file with Read and check the cited line range.
2. Compare the quoted snippet character-by-character (ignore leading whitespace).
3. Mark each claim `✅ verified`, `⚠️ minor drift (correct line is N)`, or `❌ incorrect`.
4. Cross-check coverage against every row of `bug-context.md`.
