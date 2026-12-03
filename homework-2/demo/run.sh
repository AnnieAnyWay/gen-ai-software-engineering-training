#!/usr/bin/env bash
# Start the API (:8000) and the UI (:5173), load sample data, stop both on Ctrl+C.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

(cd "$ROOT/backend" && uv sync -q && uv run uvicorn app.main:app --port 8000) &
API=$!
(cd "$ROOT/frontend" && npm install --silent && npx vite --port 5173) &
WEB=$!
trap 'kill $API $WEB 2>/dev/null' EXIT INT TERM

echo "Waiting for the API..."
until curl -sf http://localhost:8000/health >/dev/null; do sleep 0.5; done
"$ROOT/demo/load-sample-data.sh"
echo "UI:  http://localhost:5173    API docs: http://localhost:8000/docs    (Ctrl+C to stop)"
wait
