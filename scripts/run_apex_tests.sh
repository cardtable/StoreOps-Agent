#!/usr/bin/env bash
# Runs the deterministic Flow business-rule tests (no LLM involved).
#   ./scripts/run_apex_tests.sh <org-alias>
set -euo pipefail
ORG="${1:?usage: run_apex_tests.sh <org-alias>}"
sf apex run test --class-names StoreOpsFlowTest --result-format human --code-coverage --wait 20 --target-org "$ORG"
