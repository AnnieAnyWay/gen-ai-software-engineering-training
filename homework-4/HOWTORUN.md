# How to Run — Homework 4

## Prerequisites
| Tool | Version | Check |
|------|---------|-------|
| Node.js | ≥ 18 (tested on 24) | `node --version` |
| Claude Code CLI | latest, logged in | `claude --version`, then `claude` → `/login` |
| git | any | needed for `npm run reset` (uses tag `hw4-baseline`) |

No `npm install` is needed: the app has **zero dependencies**.

## 1. Run the app
```bash
cd homework-4
npm start                                   # http://localhost:3000
curl 'http://localhost:3000/products?page=1&size=3'
curl -X POST localhost:3000/cart/total -d '{"items":[{"productId":1,"quantity":1}],"coupon":"SAVE10"}'
ADMIN_TOKEN=my-token npm start              # after the fix, the admin token comes from the environment
curl -H 'x-admin-token: my-token' "localhost:3000/admin/orders?filter=status%20%3D%3D%20'paid'"
node src/cli.js 1:1 2:10 --coupon SAVE10    # CLI price calculator
```

## 2. Run the tests
```bash
npm test          # baseline + agent-generated tests (node:test)
```

## 3. Run the whole 4-agent pipeline (one command)
```bash
./run-pipeline.sh            # or: npm run pipeline
npm run pipeline:dry         # prints the agents, models, skills and tools without calling Claude
./run-pipeline.sh --from bug-fixer   # resume from a stage (earlier outputs must exist)
```
The pipeline runs agents in order, loads their skills automatically, applies quality gates and
writes all artifacts to `context/bugs/001/`. Environment: `AGENT_TIMEOUT_MS` (default 20 min per agent).

## 4. Start again from the buggy state
```bash
npm run reset      # restores src/ and tests/ from tag hw4-baseline and deletes pipeline outputs
```

## Where to look
| What | Path |
|------|------|
| Run dashboard (cost/time/gates) | `context/bugs/001/pipeline-summary.md` |
| Agent outputs | `context/bugs/001/**.md` |
| Raw agent transcripts | `context/bugs/001/logs/*.jsonl` |
| Generated tests | `tests/*.generated.test.js` |
| Before/after diff | `git diff hw4-baseline -- src tests` |
