#!/usr/bin/env bash
# Import the 100 sample tickets (CSV 50 + JSON 20 + XML 30) with auto-classification.
set -euo pipefail
API="${API_URL:-http://localhost:8000}"
FIX="$(cd "$(dirname "$0")/../backend/tests/fixtures" && pwd)"
for f in sample_tickets.csv sample_tickets.json sample_tickets.xml; do
  printf '%-22s ' "$f"
  curl -sf -F "file=@$FIX/$f" "$API/tickets/import?auto_classify=true" \
    | python3 -c 'import json,sys; s=json.load(sys.stdin); print(s["successful"], "/", s["total"], "imported,", s["failed"], "failed")'
done
