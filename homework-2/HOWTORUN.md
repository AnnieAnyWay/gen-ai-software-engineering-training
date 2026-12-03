# ▶️ How to Run: Homework 2

## 1. Prerequisites

| Tool | Version | Check | Install |
|------|---------|-------|---------|
| Python | 3.12+ | `python3 --version` | python.org or `brew install python` |
| uv | any recent | `uv --version` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Node.js + npm | 20+ | `node -v` | nodejs.org or `brew install node` |
| Docker (optional) | 24+ | `docker --version` | Docker Desktop |

All commands below run from `homework-2/`.

## 2. Quick start (one command)

```bash
./demo/run.sh
```

This installs dependencies, starts the API on **:8000** and the UI on **:5173**, and imports 100 sample tickets. Open http://localhost:5173. Press Ctrl+C to stop both.

## 3. Step by step

**Backend**

```bash
cd backend
uv sync                                   # creates .venv, installs deps + dev deps
uv run uvicorn app.main:app --reload      # http://localhost:8000, Swagger UI at /docs
```

**Frontend** (second terminal)

```bash
cd frontend
npm install
npm run dev                               # http://localhost:5173
```

**Sample data** (third terminal, with the API running)

```bash
./demo/load-sample-data.sh
```

Or click **Import** in the UI and choose a file from `backend/tests/fixtures/`.

## 4. Environment variables

No secrets or `.env` file are needed. Everything has a working default.

| Variable | Used by | Default | Purpose |
|----------|---------|---------|---------|
| `CORS_ORIGINS` | backend | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated origins allowed to call the API |
| `LOG_LEVEL` | backend | `INFO` | Python log level; classification decisions are logged as JSON |
| `VITE_API_URL` | frontend, build time | `http://localhost:8000` | API base URL baked into the UI |
| `API_URL` | demo scripts | `http://localhost:8000` | API the scripts talk to |

Example: run the UI on another port and allow it:

```bash
CORS_ORIGINS=http://localhost:3000 uv run uvicorn app.main:app
VITE_API_URL=http://localhost:8000 npx vite --port 3000
```

Storage is in memory, so restarting the API clears all tickets.

## 5. Docker

```bash
docker compose up --build
```

UI at http://localhost:8080, API at http://localhost:8000.

## 6. Tests

```bash
cd backend
uv run pytest                                              # 80 tests
uv run pytest --cov --cov-report=term --cov-report=html    # 96% coverage, report in htmlcov/index.html
uv run pytest tests/test_integration.py -v                 # one file
```

See [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) for the manual checklist and benchmarks.

## 7. API walkthrough demo

With the API running:

```bash
./demo/api-demo.sh
```

The script walks through: create with auto-classify → validation error → manual override → re-classify (override kept) → decision log → partial-failure import → malformed file → stats.

## 8. Troubleshooting

| Symptom | Fix |
|---------|-----|
| UI shows "Cannot reach the API at …" | Start the backend, or check that `VITE_API_URL` matches it |
| Browser console shows a CORS error | Add the UI's origin to `CORS_ORIGINS` and restart the API |
| `Address already in use` | Another process holds the port: `lsof -i :8000` and stop it, or pass `--port` |
| Import returns 413 | The file is over 5 MB; split it |
