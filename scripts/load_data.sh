#!/usr/bin/env bash
# (Re)generates the synthetic dataset relative to today and upserts it. Idempotent: every object
# is upserted on an external ID, so re-running also resets dates and item return statuses.
#   ./scripts/load_data.sh <org-alias> [--skip-generate]
set -euo pipefail
ORG="${1:?usage: load_data.sh <org-alias> [--skip-generate]}"
cd "$(dirname "$0")/.."
[[ "${2:-}" == "--skip-generate" ]] || python3 scripts/generate_data.py

up() { echo "==> $1"; sf data upsert bulk --sobject "$1" --file "data/$2" --external-id "$3" --target-org "$ORG" --wait 10; }
up Product__c        products.csv     SKU__c
up Contact           customers.csv    StoreOps_Customer_Id__c
up Inventory__c      inventory.csv    Inventory_Key__c
up Customer_Order__c orders.csv       Order_Number__c
up Order_Item__c     order_items.csv  Line_Key__c
echo "Loaded. Scenario reference: data/scenarios.md"
