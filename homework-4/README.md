# Homework 4 — 4-Agent Bug-Fixing Pipeline

**Author:** Anna Palashevska · **Course:** GenAI and Agentic AI for Software Engineering · **AI tools:** Claude Code (CLI, headless `claude -p`), Claude Opus / Sonnet

A Node.js mini app (an order service) with seeded bugs and vulnerabilities. A pipeline of
Claude Code agents researches, verifies, plans, fixes, reviews security and writes tests for it,
**all from one command**: `./run-pipeline.sh` (or `npm run pipeline`).

```mermaid
flowchart LR
  R[Bug Researcher<br/>sonnet] --> V[Research Verifier<br/>opus + quality skill]
  V -- "gate: quality ≥ ACCEPTABLE<br/>else re-research" --> P[Bug Planner<br/>opus]
  P --> F[Bug Fixer<br/>sonnet]
  F -- "gate: npm test green" --> S[Security Verifier<br/>opus + severity skill]
  F --> T[Unit Test Generator<br/>sonnet + FIRST skill]
  S -- "gate: no OPEN CRITICAL/HIGH<br/>else remediation loop → Fixer" --> D((Done))
  T -- "gate: tests green" --> D
```

## Pipeline diagram

```mermaid
flowchart TD
  CMD(["./run-pipeline.sh"]) --> ORCH["Orchestrator<br/>reads agents/*.agent.md frontmatter<br/>auto-loads skills"]
  BC[/"bug-context.md"/] --> R

  ORCH --> R["1 · Bug Researcher<br/>sonnet"]
  R --> CR[/"codebase-research.md"/]
  CR --> V["2 · Research Verifier<br/>opus"]
  SK1{{"skill: research-quality-measurement"}} -.-> V
  V --> VR[/"verified-research.md"/]
  VR --> G1{"Gate: quality<br/>≥ ACCEPTABLE?"}
  G1 -- "no → feedback loop" --> R
  G1 -- yes --> P["3 · Bug Planner<br/>opus"]
  P --> IP[/"implementation-plan.md"/]
  IP --> F["4 · Bug Fixer<br/>sonnet"]
  F --> FS[/"fix-summary.md + fixed src/"/]
  FS --> G2{"Gate: npm test<br/>green?"}
  G2 -- no --> STOP(["❌ stop"])
  G2 -- yes --> PAR(("parallel"))
  PAR --> S["5a · Security Verifier<br/>opus · read-only guard"]
  PAR --> T["5b · Unit Test Generator<br/>sonnet · src/ guard"]
  SK3{{"skill: security-severity-rubric"}} -.-> S
  SK2{{"skill: unit-tests-FIRST"}} -.-> T
  S --> SR[/"security-report.md"/]
  T --> TR[/"test-report.md + tests/*.generated.test.js"/]
  SR --> G3{"Gate: no OPEN<br/>CRITICAL/HIGH?"}
  G3 -- "no → remediation round" --> F
  G3 -- yes --> FIN
  TR --> FIN{"Gate: final<br/>test suite"}
  FIN --> DONE(["✅ pipeline-summary.md<br/>run-log.json"])

  classDef opus fill:#5b3cc4,color:#fff,stroke:#3d2690
  classDef sonnet fill:#1f6feb,color:#fff,stroke:#174ea6
  classDef gate fill:#fff4ce,color:#000,stroke:#b58900
  classDef file fill:#eef2f5,color:#000,stroke:#8a99a8
  class V,P,S opus
  class R,F,T sonnet
  class G1,G2,G3,FIN gate
  class BC,CR,VR,IP,FS,SR,TR file
```
<sub>Purple = Opus (judgement-heavy) · Blue = Sonnet (routine/tool-heavy) · Yellow = quality gates · dashed = skill injected into the agent</sub>

## Results of the committed run
| | Before (tag `hw4-baseline`) | After pipeline |
|---|---|---|
| Seeded defects | 3 bugs + 2 security issues | all fixed ([fix-summary](context/bugs/001/fix-summary.md)) |
| Research quality | – | **EXCELLENT** ([verified-research](context/bugs/001/research/verified-research.md)) |
| Open CRITICAL/HIGH | 2 | **0** ([security-report](context/bugs/001/security-report.md)) |
| Tests | 5 | **40 passing** (35 generated, [test-report](context/bugs/001/test-report.md)) |
| Cost / time | – | ≈ $1.51 · ≈ 3.5 min ([pipeline-summary](context/bugs/001/pipeline-summary.md)) |

## Sample app (`src/`)
Zero-dependency Node.js HTTP API and CLI: `/products` (paging), `/cart/total` (pricing, coupons, bulk discount) and `/admin/orders` (token-protected filter).

| ID | Seeded defect | Fix applied by agents |
|----|---------------|-----------------------|
| BUG-1 | `paginate` start index `p * s` skipped the first page | `(p - 1) * s`, plus clamping of invalid input |
| BUG-2 | `roundMoney` used `Math.round(v*100/100)`, which drops cents | `Math.round(v*100)/100` |
| BUG-3 | Bulk discount used `qty > 10` instead of `>= 10` | `>=` |
| SEC-1 | `filter` evaluated with `new Function` + `with`: **RCE** | whitelisted regex parser; anything else returns 400 |
| SEC-2 | Hardcoded admin token, loose `==` | `process.env.ADMIN_TOKEN` + `crypto.timingSafeEqual` on SHA-256 digests |

Details and how to reproduce: [context/bugs/001/bug-context.md](context/bugs/001/bug-context.md).

## Agents and model choice
All agents live in [`agents/`](agents). Model, skills, tool allowlist, inputs, outputs, gate and guards are set in each file's **frontmatter**, and the orchestrator reads them from there.

| Agent | Model | Why this model |
|-------|-------|----------------|
| bug-researcher (supporting) | `sonnet` | Code search and reading: needs many tool calls, moderate reasoning. Sonnet is fast and cheap. Its mistakes are caught by the verifier. |
| **research-verifier** | `opus` | Fact-checking needs precision and strict judgement. It is the quality gate for everything downstream. |
| bug-planner (supporting) | `opus` | Designing a correct, minimal and *secure* fix is the hardest reasoning step. |
| **bug-fixer** | `sonnet` | Mechanical work: it applies an exact before/after plan. A strong model adds little here. |
| **security-verifier** | `opus` | Adversarial thinking (injection, timing attacks, DoS) benefits most from the strongest model. |
| **unit-test-generator** | `sonnet` | Writing test scaffolding is routine. Sonnet writes good `node:test` code quickly. |

The expensive model goes to the judgement-heavy stages. The cheaper model handles the volume of tool calls.

## Skills (`skills/`)
- [`research-quality-measurement.md`](skills/research-quality-measurement.md) (Task 1.2): scores 4 dimensions × 0–3, maps the total to EXCELLENT / GOOD / ACCEPTABLE / POOR / UNRELIABLE, and defines a machine-readable `Research Quality:` line that the gate parses.
- [`unit-tests-FIRST.md`](skills/unit-tests-FIRST.md) (Task 4.2): Fast, Independent, Repeatable, Self-validating and Timely, each with concrete rules and a checklist.
- [`security-severity-rubric.md`](skills/security-severity-rubric.md) (**extra**): CVSS-lite rubric for CRITICAL…INFO, an OWASP checklist, the finding format and an `Open Findings:` gate line.

The orchestrator loads skills **automatically**. Each skill listed in an agent's frontmatter is appended to that agent's system prompt.

## Beyond the minimum requirements
1. **Data-driven orchestrator** ([`pipeline/run-pipeline.mjs`](pipeline/run-pipeline.mjs)). Adding or retuning an agent means editing markdown only.
2. **Quality gates and feedback loops.** If research quality is below ACCEPTABLE, the researcher runs again with the verifier's discrepancies. If the fixer leaves tests failing, the pipeline stops. If CRITICAL/HIGH findings remain open, the bug-fixer gets one **security remediation round**, then security and tests run again.
3. **Parallel fan-out.** The Security Verifier and the Unit Test Generator run at the same time, as in the task diagram.
4. **Least privilege for agents.** Each agent has a tool allowlist. For example, the Bash rules allow only `npm test` and `node --test`. **Hash guards** also fail the run if the "report only" Security Verifier or the Unit Test Generator modifies `src/`.
5. **Observability.** Tool calls stream live in the terminal. Per-agent JSONL transcripts go to `logs/`, and `run-log.json` plus `pipeline-summary.md` record time, turns, cost and gate results.
6. **Developer tooling.** `--dry-run`, `--from <stage>` to resume, `--bug <id>` for other bug folders, and `npm run reset` to restore the buggy baseline from a git tag.

## Project structure
```
homework-4/
├── run-pipeline.sh            # single-command entry
├── pipeline/run-pipeline.mjs  # orchestrator
├── agents/                    # 4 required + 2 supporting *.agent.md
├── skills/                    # 3 skills
├── src/  tests/               # app (fixed) + baseline and generated tests
├── context/bugs/001/          # bug-context, research/, plan, fix-summary, security-report, test-report, pipeline-summary, logs/
├── scripts/reset-app.sh
└── docs/screenshots/
```

## How AI was used
- I used Claude Code (Opus) to design the plan, write the app with its seeded defects, and write the agents, skills and orchestrator. I then reviewed each one.
- The fixes, reports and generated tests in `context/` and `tests/*.generated.test.js` were **produced by the pipeline agents**, not written by hand.
- **What I checked myself:** the `git diff hw4-baseline -- src`, the CLI and curl reproductions, and the security report's findings. During the manual check I found an *unseeded* bug in `src/cli.js`: the first item was dropped when `--coupon` was missing. I fixed it by hand. The agents had correctly limited themselves to the scope in bug-context.
- **Challenges:** (1) making the agents' output parseable for gates, solved with fixed "gate lines" defined in the skills; (2) preventing the parallel agents from interfering, solved by giving them separate writable areas plus hash guards; (3) keeping the dry run independent of earlier outputs.
- Remaining MEDIUM/LOW findings (body size limit, quantity validation, error leakage, token in git history) are documented in the security report as follow-ups. They are outside the scope of bug 001.

See [HOWTORUN.md](HOWTORUN.md) for setup, running and testing.

## Screenshots (`docs/screenshots/`)
| | |
|---|---|
| **Pipeline run**: agents, models, skills, live tool calls, gates | ![](docs/screenshots/01-pipeline-run.png) |
| **Fixes**: `git diff hw4-baseline -- src` | ![](docs/screenshots/02-fix-diff.png) |
| **Security scan**: security-report.md | ![](docs/screenshots/03-security-report.png) |
| **Unit tests**: 40/40 passing (35 generated by the agent) | ![](docs/screenshots/04-unit-tests.png) |
| **Run summary**: cost, time, gates | ![](docs/screenshots/05-pipeline-summary.png) |
| **AI interaction**: building the app with Claude Code | ![](docs/screenshots/06-claude-session.png) |
