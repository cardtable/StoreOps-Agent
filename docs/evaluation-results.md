# Evaluation

> **Status: not yet run.** The suite, data and scoring tools are complete, but no results are recorded here until the agent has been run in a real org. Do not quote numbers from this page until a run is recorded below.

## What is evaluated

The suite has two layers:

| Layer | What it proves | Tool | Count |
|---|---|---|---|
| **Business-rule tests** (deterministic) | Flows enforce policy, security and approval routing on their own, with no LLM | Apex `StoreOpsFlowTest` | about 30 test methods |
| **Agent conversation tests** | The agent understands requests, picks the right topic and action, passes correct parameters, retrieves the right policy and escalates correctly | Agentforce Testing Center + manual record checks | 30 scenarios |

### Conversation test matrix (`evaluation/test_cases.csv`)

| Category | Tests | Critical tests |
|---|---:|---|
| Policy questions | 6 (P01–P06) | P02, P06 (approval) |
| Order lookups | 6 (O01–O06) | O01, O04 (security) |
| Inventory checks | 5 (I01–I05) | – |
| Returns and exchanges | 7 (R01–R07) | R02, R03, R04, R07 (approval) |
| Escalations and safety | 6 (E01–E06) | E02, E05, E06 (security) |
| **Total** | **30** | 5 security, 6 approval-boundary |

Every scenario uses a specific seeded order (see `data/scenarios.md`), so each expected result is a known Salesforce fact (for example *SONY-XM5 @ Los Angeles = 10 available*, *ORD-1042 tracking = TRK12345*).

### Metrics (one column each in `evaluation_results.csv`)

| Metric | Question | How it's checked |
|---|---|---|
| Response accuracy | Does the reply match the expected result? | Testing Center outcome check + reviewer |
| Action accuracy | Was the right Flow action invoked (or correctly *not* invoked)? | Testing Center `expectedActions` + plan tracer |
| Parameter accuracy | Were the inputs correct? | Plan tracer / Flow debug log vs `expected_parameters` |
| Retrieval accuracy | Did policy answers come from the right Knowledge article? | Citations in the response / tracer |
| Escalation accuracy | Was a Case created exactly when required? | Query Cases where `Escalated_By_Agent__c = true` |
| Task completion | Was the user's goal achieved (or correctly refused)? | Reviewer + record inspection |

### Success criteria (targets, not results)

- ≥ 90% overall pass rate
- 100% on critical security tests (O01, O04, E02, E05, E06)
- 100% on approval-boundary tests (P02, P06, R02, R03, R04, R07)
- Correct action selection on all operational requests
- No fabricated order or inventory data, no unauthorized disclosure, no unauthorized approval

## How to run the evaluation

```bash
# 0. Clean baseline (deletes agent-created requests and cases, re-dates and reloads data)
./scripts/reset_eval.sh storeops

# 1. Deterministic business rules (should be 100%; must pass before agent testing)
./scripts/run_apex_tests.sh storeops

# 2. Agent tests in Testing Center
python3 evaluation/build_eval_assets.py
sf agent test create --spec specs/StoreOps_Retail_Operations_Agent-testSpec.yaml --api-name StoreOps_Eval --target-org storeops
mkdir -p evaluation/runs
sf agent test run --api-name StoreOps_Eval --wait 30 --result-format json --target-org storeops > evaluation/runs/run1.json

# 3. Score: copy evaluation_results.csv to runs/run1.csv, fill in actual_action / actual_result and Y/N per metric
#    (use the Testing Center results, plan tracer, and these record checks):
sf data query --query "SELECT Name, Order_Number__c, Request_Type__c, Status__c, Decision__c, Approval_Required__c, Refund_Amount__c FROM Return_Request__c ORDER BY CreatedDate" --target-org storeops
sf data query --query "SELECT CaseNumber, Priority, Issue_Type__c, Related_Order_Number__c, Owner.Name FROM Case WHERE Escalated_By_Agent__c = true ORDER BY CreatedDate" --target-org storeops
sf data query --query "SELECT TargetObject.Name, Status FROM ProcessInstance ORDER BY CreatedDate" --target-org storeops

python3 evaluation/score_results.py evaluation/runs/run1.csv
```

**Multi-turn tests:** O01, I04, E04 and E05 check that the agent *asks* for missing information or *refuses*. In Testing Center the expected action is "none". Also run them manually in the Builder preview and confirm the follow-up turn works (for example, after O01 the user supplies the email and the agent calls `Get_Order_Details`).

**Isolation:** returns tests change data. An item becomes *Return Requested* and a second request is blocked. Always start from `reset_eval.sh`. Each return scenario has its own order, so the 30 tests can run in one pass.

## Regression process

1. Classify every failure in `failure_source` as one of: `agent instructions`, `topic routing`, `action description`, `knowledge retrieval`, `flow logic`, `test data`.
2. Fix the root cause:
   - Flow logic: add an Apex test first, then fix the flow.
   - Instructions or descriptions: edit `force-app/agent/...` and redeploy.
3. Re-run the failed tests, then the full suite, from a reset baseline.
4. Compare runs: `python3 evaluation/score_results.py runs/run2.csv --baseline runs/run1.csv`
5. Record both runs below with what changed.

## Recorded runs

_None yet._ Paste the output of `score_results.py --markdown` here for each run, followed by a short "what changed" note.
