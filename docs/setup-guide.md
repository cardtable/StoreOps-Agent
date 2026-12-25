# Setup Guide: from an empty org to a working agent

This takes about 45–60 minutes the first time. Commands assume the org alias `storeops`.

## 0. Prerequisites

| Need | How |
|---|---|
| Salesforce org with Agentforce | Sign up at https://developer.salesforce.com/signup. Then check **Setup → Agentforce Agents**. If you can't create agents, request an Agentforce-enabled Developer Edition (Trailhead's "Agentforce" playgrounds work too). |
| Salesforce CLI | `npm install --global @salesforce/cli` on **Node 22 LTS** (Node 23 breaks the CLI), then `sf --version` |
| Python 3.9+ | Used only for the data and evaluation scripts (standard library only) |

```bash
sf org login web --alias storeops --set-default
```

## 1. Enable features in Setup (manual, one time)

1. **Einstein / Agentforce:** Setup → *Einstein Setup* → turn on Einstein. Setup → *Agentforce Agents* → turn on Agentforce.
2. **Knowledge:** Setup → *Knowledge Settings* → enable Lightning Knowledge.
3. **Knowledge user:** Setup → Users → edit your user → check **Knowledge User**.
4. **Data Cloud** (needed by Agentforce Data Libraries in most orgs): Setup → *Data Cloud Setup* → Get Started. Provisioning can take a while, so start it early.

## 2. Deploy metadata

```bash
./scripts/deploy.sh storeops core        # objects, flows, approval process, queues, perm sets, app + runs StoreOpsFlowTest
./scripts/deploy.sh storeops knowledge   # Policy_Body__c field, then creates and publishes the 5 policy articles
./scripts/deploy.sh storeops agent       # 5 agent actions (GenAiFunction) + 4 topics (GenAiPlugin)
```

The `core` deploy runs the Apex suite `StoreOpsFlowTest`, about 30 tests covering every business rule. If any test fails, the deploy is rolled back, so business-rule regressions can't reach the org.

> **If the flows deploy as inactive:** production-type orgs (including Developer Edition) can keep deployed flows inactive. Open Setup → Flows and activate the seven `StoreOps` flows, or enable *Setup → Process Automation Settings → Deploy processes and flows as active* and deploy again.

## 3. Add people to the queues

Setup → Queues:

- **StoreOps Escalations**: add the employees who handle escalated Cases.
- **StoreOps Returns Approvers**: add the returns managers. These are the approvers in the *Return Request Approval* process.

For a solo demo, add yourself to both.

## 4. Load the synthetic data

```bash
./scripts/load_data.sh storeops
```

This regenerates the CSVs with dates relative to today, then upserts products, customers (Contacts), inventory, orders and order items. It is idempotent, so you can re-run it any time. See `data/scenarios.md` for which order supports which test.

## 5. Verify business logic without the LLM

```bash
./scripts/run_apex_tests.sh storeops
```

You can also run a Flow by hand: Setup → Flows → *Process Return or Exchange* → **Debug**. Use inputs `ORD-1001`, `jordan.lee@example.com`, `HH-KTL-ELEC`, `Return`, `changed my mind`, `unopened`. You should get `outDecision = Request Created`.

## 6. Create and configure the agent

Follow [agentforce-configuration.md](agentforce-configuration.md). In short:

1. Create a **StoreOps Retail Operations Agent** (Agentforce Service Agent template).
2. Assign the permission sets **StoreOps Agent Access** and **StoreOps Agent Knowledge** to the agent's user.
3. Add the 4 StoreOps topics from the asset library and remove unrelated default topics.
4. Create a data library for the StoreOps Knowledge articles and add *Answer Questions with Knowledge* to *Policy Assistant*.
5. Paste the agent-level instructions.
6. Activate the agent.

## 7. Run the evaluation

See [evaluation-results.md](evaluation-results.md#how-to-run-the-evaluation).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Knowledge__kav` errors when deploying `knowledge` | Knowledge isn't enabled, or your user isn't a Knowledge User (step 1). |
| `GenAiFunction` / `GenAiPlugin` deploy errors | Agentforce isn't enabled (step 1). You can also create the actions in Agent Builder (*New Action → Flow*) using the descriptions in `force-app/agent/default/genAiFunctions/*/…genAiFunction-meta.xml`. |
| Agent says it can't access the action | Assign **StoreOps Agent Access** to the agent user (Setup → Users → the "EinsteinServiceAgent" user). |
| Return requests stay *Pending Review* with no approval | Check `Approval_Routing_Error__c` on the request. Usually the approval process is inactive or the approvers queue has no members. |
| `sf` crashes with `Cannot read properties of undefined (reading 'bind')` | The Salesforce CLI doesn't work on Node 23. Use Node 22 LTS (`nvm use 22`), or run `npx -p node@22 -p @salesforce/cli -c 'sf ...'`. |
| Return-window tests fail on a later day | Dates are relative. Re-run `./scripts/reset_eval.sh storeops`. |
