#!/usr/bin/env bash
# Walk through the API: create -> auto-classify -> manual override -> history -> invalid import -> stats.
# Needs a running API (demo/run.sh or `uv run uvicorn app.main:app`).
set -euo pipefail
API="${API_URL:-http://localhost:8000}"
FIX="$(cd "$(dirname "$0")/../backend/tests/fixtures" && pwd)"
j() { python3 -m json.tool; }
step() { printf '\n\033[1m== %s\033[0m\n' "$1"; }

step "Create a ticket with auto-classification"
T=$(curl -s -X POST "$API/tickets?auto_classify=true" -H 'Content-Type: application/json' -d '{
  "customer_id":"DEMO-1","customer_email":"demo@example.com","customer_name":"Demo User",
  "subject":"Cannot log in to my account",
  "description":"I cannot access my account: the password reset link fails. This is critical.",
  "metadata":{"source":"web_form","device_type":"desktop"}}')
echo "$T" | j
ID=$(echo "$T" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')

step "Validation error (400)"
curl -s -X POST "$API/tickets" -H 'Content-Type: application/json' \
  -d '{"customer_id":"X","customer_email":"bad","customer_name":"X","subject":"","description":"short"}' | j

step "Manual override: agent sets category to billing_question"
curl -s -X PUT "$API/tickets/$ID" -H 'Content-Type: application/json' -d '{"category":"billing_question"}' \
  | python3 -c 'import json,sys; t=json.load(sys.stdin); print(t["category"], "manual_override =", t["manual_override"])'

step "Auto-classify again: suggestion is not applied over the manual override"
curl -s -X POST "$API/tickets/$ID/auto-classify" \
  | python3 -c 'import json,sys; r=json.load(sys.stdin); print({k: r[k] for k in ("category","priority","confidence","applied","reasoning")})'

step "Classification decision log"
curl -s "$API/tickets/$ID/classification-history" | j

step "Import a file with 3 valid and 3 invalid rows"
curl -s -F "file=@$FIX/invalid_tickets.csv" "$API/tickets/import" | j

step "Malformed file (400)"
curl -s -F "file=@$FIX/malformed.json" "$API/tickets/import" | j

step "Dashboard stats"
curl -s "$API/stats" | j
