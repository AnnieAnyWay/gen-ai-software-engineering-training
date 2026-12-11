# How to run / review Homework 3

There's no application to run in this homework. The deliverable is a specification package.

## Read in this order (≈ 30 min)
1. `README.md`: summary, rationale and the best-practices map.
2. `specification.md`:
   - §1–2: objective and mid-level objectives
   - §3: performance, reliability, security and audit targets
   - §4: implementation guardrails
   - §6: the 29 low-level tasks
   - §7–9: edge cases, traceability and verification
3. `agents.md` and `.claude/rules/fintech-card-service.md`: how an AI agent should behave.
4. `speckit/`: the Spec Kit drafts the spec was built from (start with `specs/001-virtual-card-lifecycle/analysis.md`).

## Quick self-checks
```bash
cd homework-3
grep -cE "^### [0-9]+\. " specification.md                    # number of low-level tasks (29)
grep -oE "EC-[0-9]+" specification.md | sort -u | wc -l  # distinct edge cases (26)
grep -c "\*\*AC:\*\*" specification.md                  # tasks with acceptance criteria (29)
grep -n "NEEDS CLARIFICATION" -r speckit/specs || echo "no open clarifications"
```

## Re-run the Spec Kit tooling (optional)
Requires `uv`. Install the CLI with `uv tool install specify-cli --from git+https://github.com/github/spec-kit.git`.
Then open Claude Code inside `homework-3/speckit/`. The `/speckit-*` skills in `speckit/.claude/skills/` become available, for example `/speckit-analyze`.

## Use the spec with an AI agent
Open Claude Code in `homework-3/`. `CLAUDE.md` loads the spec and `agents.md`, and the rules load for code paths. Then ask, for example:
"Implement Task 4 from specification.md §6 and its tests."
