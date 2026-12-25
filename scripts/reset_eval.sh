#!/usr/bin/env bash
# Resets the org to a clean evaluation baseline: deletes agent-created return requests and cases,
# then reloads (re-dated) data so every scenario order is back in its original state.
#   ./scripts/reset_eval.sh <org-alias>
set -euo pipefail
ORG="${1:?usage: reset_eval.sh <org-alias>}"
cd "$(dirname "$0")/.."
sf apex run --file scripts/apex/reset_eval_data.apex --target-org "$ORG"
./scripts/load_data.sh "$ORG"
