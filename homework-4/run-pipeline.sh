#!/usr/bin/env bash
# Single-command entry point: ./run-pipeline.sh [--bug 001] [--dry-run] [--from <agent>]
set -euo pipefail
cd "$(dirname "$0")"
command -v claude >/dev/null || { echo "Claude Code CLI ('claude') not found in PATH"; exit 1; }
exec node pipeline/run-pipeline.mjs "$@"
