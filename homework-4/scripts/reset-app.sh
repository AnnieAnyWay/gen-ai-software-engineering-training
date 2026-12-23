#!/usr/bin/env bash
# Restore the seeded (buggy) app and remove pipeline outputs so the pipeline can be re-run.
set -euo pipefail
cd "$(dirname "$0")/.."
git checkout hw4-baseline -- src tests
rm -f tests/*.generated.test.js
B=context/bugs/001
rm -rf "$B/logs" "$B/research" "$B/implementation-plan.md" "$B/fix-summary.md" "$B/security-report.md" "$B/test-report.md" "$B/pipeline-summary.md"
echo "Reset to baseline (tag hw4-baseline)."
