#!/usr/bin/env bash
# Deploys StoreOps in dependency order.
#   ./scripts/deploy.sh <org-alias> [core|knowledge|agent|all]
# Prerequisites are described in docs/setup-guide.md (Knowledge and Agentforce must be enabled in Setup first).
set -euo pipefail
ORG="${1:?usage: deploy.sh <org-alias> [core|knowledge|agent|all]}"
STEP="${2:-all}"
cd "$(dirname "$0")/.."

core() {
  echo "==> [1/3] Core: objects, fields, flows, approval process, queues, permission sets, app, Apex tests"
  sf project deploy start --source-dir force-app/main --target-org "$ORG" \
     --test-level RunSpecifiedTests --tests StoreOpsFlowTest --wait 30
  sf org assign permset --name StoreOps_Operations --target-org "$ORG" || true
}
knowledge() {
  echo "==> [2/3] Knowledge: Policy_Body__c field + permission set, then create & publish the 5 articles"
  sf project deploy start --source-dir force-app/knowledge --target-org "$ORG" --wait 20
  sf org assign permset --name StoreOps_Agent_Knowledge --target-org "$ORG" || true
  sf apex run --file scripts/apex/create_knowledge_articles.apex --target-org "$ORG"
}
agent() {
  echo "==> [3/3] Agentforce: 5 agent actions (GenAiFunction) + 4 topics (GenAiPlugin)"
  sf project deploy start --source-dir force-app/agent --target-org "$ORG" --wait 20
}

case "$STEP" in
  core) core ;; knowledge) knowledge ;; agent) agent ;;
  all) core; knowledge; agent ;;
  *) echo "unknown step $STEP"; exit 1 ;;
esac
echo "Done. Next: ./scripts/load_data.sh $ORG, then configure the agent (docs/agentforce-configuration.md)."
