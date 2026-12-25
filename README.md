# StoreOps Agent

**AI-powered retail operations agent built on Salesforce Agentforce, Flows, Knowledge and Cases.**

StoreOps is an Agentforce agent for a fictional retailer, *StoreOps Retail* (electronics, clothing, household). It answers policy questions from Salesforce Knowledge, looks up orders after verifying identity, checks store inventory, and processes returns and exchanges. Unresolved or high-risk requests go to humans through an approval process and Cases.

The main design choice: **the LLM decides what to ask and which tool to call; Salesforce Flows decide what is allowed.** Every business rule (return windows, final sale, approval thresholds, identity verification, fraud priority) is enforced in Flow logic and covered by deterministic Apex tests. It does not depend on the prompt.

> **Status:** implementation complete as deployable metadata. Agent evaluation results are **not yet recorded**; see [Evaluation](#evaluation). All data is synthetic (`@example.com`).

---

## Contents

1. [Business problem](#business-problem)
2. [Architecture](#architecture)
3. [Repository layout](#repository-layout)
4. [Data model](#data-model)
5. [Knowledge base](#knowledge-base)
6. [Flows (agent tools)](#flows-agent-tools)
7. [Agentforce configuration](#agentforce-configuration)
8. [Tool-calling examples](#tool-calling-examples)
9. [Human approval workflow](#human-approval-workflow)
10. [Evaluation](#evaluation)
11. [Quick start](#quick-start)
12. [Known limitations](#known-limitations)

---

## Business problem

Retail support teams spend much of their time on repetitive questions: *where is my order*, *is this in stock*, *can I return this*. Automating those with a chatbot is risky:

- it can **invent** order statuses or stock levels,
- it can **leak** order details to whoever knows an order number,
- it can be **talked into** refunds or policy exceptions.

StoreOps automates the routine work and gives the LLM no power over those three risks. It cannot fabricate data because every fact comes from a Flow. It cannot leak data because the Flows verify identity. It cannot grant refunds because approvals live in a Salesforce approval process that only humans act on.

## Architecture

```mermaid
flowchart LR
    U[Customer / associate] --> A[Agentforce agent]
    A --> T1[Policy Assistant] -->|Answer w/ Knowledge| K[(5 Knowledge articles)]
    A --> T2[Order Management] --> F1[Get_Order_Details]
    A --> T3[Inventory Management] --> F2[Check_Inventory]
    A --> T4[Returns & Escalations] --> F3[Process_Return_Exchange] & F4[Escalate_To_Case] & F5[Get_Return_Status]
    F3 -->|creates| R[(Return_Request__c)] -->|auto-submit if approval required| AP[Approval process] --> Q1[[Returns Approvers queue]]
    F4 -->|creates| C[(Case)] --> Q2[[Escalations queue]]
```

| Layer | Enforces | LLM can bypass? |
|---|---|---|
| Agent and topic instructions | Collecting inputs, tone, when to escalate | n/a |
| **Flows** | Identity verification, windows, final sale, thresholds, stock, category | **No** |
| **Record-triggered flow + approval process** | Approval-required requests reach a human | **No** |
| **Permission sets** | Agent user can run only the 5 flows; no object access | **No** |

Details, diagrams and design deviations: [docs/architecture.md](docs/architecture.md).

## Repository layout

```text
StoreOps-Agent/
├── README.md
├── sfdx-project.json                 # 3 package dirs, deployed in order: main → knowledge → agent
├── force-app/
│   ├── main/default/                 # core (deploy first)
│   │   ├── objects/                  # Product, Inventory, Customer Order, Order Item, Return Request + Case/Contact fields
│   │   ├── flows/                    # 5 agent flows + 2 record-triggered approval flows
│   │   ├── approvalProcesses/        # Return_Request_Approval
│   │   ├── workflows/                # approval field updates
│   │   ├── queues/                   # StoreOps Escalations, StoreOps Returns Approvers
│   │   ├── permissionsets/           # StoreOps_Operations (staff), StoreOps_Agent_Access (agent user)
│   │   ├── classes/StoreOpsFlowTest.cls   # 30 deterministic business-rule tests
│   │   └── applications/, tabs/, layouts/
│   ├── knowledge/default/            # Knowledge__kav.Policy_Body__c + perm set (needs Knowledge enabled)
│   └── agent/default/                # genAiFunctions (5 actions), genAiPlugins (4 topics) (needs Agentforce)
├── knowledge/articles/*.md           # policy source of truth → Apex publisher + docs/retail-policies.md
├── data/                             # synthetic CSVs (Bulk API format) + scenarios.md
├── evaluation/                       # test_cases.csv (30), evaluation_results.csv, scoring + spec builder
├── specs/                            # Agentforce Testing Center test spec (generated)
├── scripts/                          # deploy, load data, reset, run tests, data + knowledge builders
├── tools/metadata-generators/        # Python generators for objects, flows and agent metadata (with Flow reference validation)
├── docs/                             # architecture, policies, flows, agent config, setup, evaluation, demo
└── screenshots/
```

## Data model

| Object | Purpose | Highlights |
|---|---|---|
| `Product__c` | Catalog (20) | `SKU__c` ext ID, `Category__c`, `Price__c`, `Returnable__c`, `Final_Sale__c`, `Search_Keywords__c` |
| `Inventory__c` | Stock per store (30) | `Quantity_On_Hand__c`, `Quantity_Reserved__c`, **`Quantity_Available__c` = MAX(0, on hand − reserved)** (formula) |
| `Customer_Order__c` | Orders (50) | `Order_Number__c`, `Customer_Email__c` (verification), `Delivery_Date__c` (window start), tracking |
| `Order_Item__c` | Lines (77) | `Return_Status__c`, formula fields for SKU/category/returnable |
| `Return_Request__c` | Every policy decision (audit trail) | `RR-#####`, `Status__c`, `Decision__c`, `Decision_Explanation__c`, `Approval_Required__c`, `Refund_Amount__c` |
| `Case` | Human escalation | `Escalation_Reason__c`, `Related_Order_Number__c`, `Agent_Confidence__c`, `Approval_Required__c`, `Agent_Recommendation__c`, `Related_Return_Request__c` |
| `Contact` | Customers (20) | `StoreOps_Customer_Id__c` ext ID |

```text
Contact ─< Customer_Order__c ─< Order_Item__c >─ Product__c ─< Inventory__c
                                     │
                                     └─< Return_Request__c ─< Case (when escalated)
```

## Knowledge base

Five articles: [Return Policy](knowledge/articles/01-return-policy.md), [Exchange Policy](knowledge/articles/02-exchange-policy.md), [Shipping Policy](knowledge/articles/03-shipping-policy.md), [Warranty Policy](knowledge/articles/04-warranty-policy.md) and [Escalation SOP](knowledge/articles/05-escalation-sop.md). `scripts/build_knowledge.py` compiles them into an idempotent Apex script that creates and publishes them, and into [docs/retail-policies.md](docs/retail-policies.md). That document ends with a table mapping **each rule to the Flow element and Apex test that enforce it**.

## Flows (agent tools)

| Flow | Type | What it does |
|---|---|---|
| `Get_Order_Details` | Autolaunched | Order status, tracking and items, **only if the email matches**. Unknown order and wrong email return the same generic message. |
| `Check_Inventory` | Autolaunched | Available quantity by SKU *or* product keyword. Normalizes "LA/NYC/SF". Returns matches when ambiguous instead of guessing. Lists other stores with stock. |
| `Process_Return_Exchange` | Autolaunched | Full return/exchange policy engine. Creates `Return_Request__c` with decision, status and explanation. Never issues refunds. |
| `Escalate_To_Case` | Autolaunched | Case in the Escalations queue with structured context. Fraud is forced to High priority. |
| `Get_Return_Status` | Autolaunched | Verified status lookup, so the agent can report a manager's decision. |
| `Return_Request_Submit_For_Approval` | Record-triggered | Auto-submits approval-required requests to the approval process. |
| `Return_Request_Sync_Item_Status` | Record-triggered | On rejection, resets the order item so the customer isn't blocked. |

Return decision rules as implemented:

| Condition | Result |
|---|---|
| Eligible standard return | Request created (Submitted) |
| Outside window (Electronics 15 days, others 30 days) | Rejected |
| Final-sale item | Rejected (defective final-sale goes to review) |
| Opened electronics, or condition not stated | Pending approval |
| Defective | Pending approval, regardless of window |
| Refund > $300 | Pending approval + `outEscalationRecommended` → Case |
| Exchange: replacement in stock, same category | Request created |
| Exchange: replacement out of stock | Unavailable (no record) |
| Exchange: different category | Rejected |
| Exchange: abs(price difference) > $50 | Pending approval |

Full logic diagrams: [docs/flow-documentation.md](docs/flow-documentation.md).

## Agentforce configuration

The agent is **StoreOps Retail Operations Agent** (Service Agent template) with four topics:

| Topic | Actions | Data |
|---|---|---|
| Policy Assistant | Answer Questions with Knowledge | Knowledge data library |
| Order Management | Get Order Details | – |
| Inventory Management | Check Inventory | – |
| Returns and Escalations | Process Return or Exchange, Check Inventory, Get Return Request Status, Escalate to Case | – |

Topics, scopes, instructions and actions are deployed as metadata (`force-app/agent`). The agent shell, its user, the data library and the agent-level instructions are configured in Agent Builder. Steps and the full instruction text are in [docs/agentforce-configuration.md](docs/agentforce-configuration.md).

## Tool-calling examples

**Verified order lookup**
```text
User:  Where is order ORD-1042?
Agent: I can look that up. What's the email address on the order?
User:  alex.rivera@example.com
→ Get_Order_Details(inOrderNumber="ORD-1042", inCustomerEmail="alex.rivera@example.com")
← outSuccess=true, outOrderStatus="Shipped", outTrackingNumber="TRK12345", outItemSummary="1 x Sony WH-1000XM5 Headphones ..."
Agent: Order ORD-1042 has shipped. Tracking number TRK12345 ...
```

**Inventory with reserved stock**
```text
User:  Do you have the Sony headphones in LA?
→ Check_Inventory(inProductSKU="Sony headphones", inStoreLocation="LA")
← outSKU="SONY-XM5", outStoreLocation="Los Angeles", outAvailableQuantity=10, outInStock=true   (12 on hand − 2 reserved)
```

**High-value defective return → approval + Case**
```text
User:  My Galaxy Tab from ORD-1008 is defective, I want a refund. grace.thompson@example.com
→ Process_Return_Exchange(inOrderNumber="ORD-1008", inSKU="SAMS-TAB-S9", inRequestType="Return", inReason="defective", ...)
← outDecision="Pending Approval", outApprovalRequired=true, outEscalationRecommended=true, outRequestID="RR-00007"
→ Escalate_To_Case(inIssueType="High-Value Refund", inReturnRequestID="RR-00007", inApprovalRequired=true, ...)
← outCaseNumber="00001026"
Agent: I've submitted return request RR-00007 for review by a StoreOps manager. Defective items are reviewed even outside
       the normal window. I've also opened case 00001026. No refund has been approved yet ...
```
*(The record numbers above are illustrative.)*

## Human approval workflow

1. `Process_Return_Exchange` creates a `Return_Request__c` with `Status__c = Pending Review` and `Approval_Required__c = true`.
2. The record-triggered flow `Return_Request_Submit_For_Approval` submits it to **Return_Request_Approval**. The LLM is not involved in this step.
3. A member of **StoreOps Returns Approvers** approves or rejects it. Field updates set `Status__c` to `Approved` or `Rejected`. On rejection, the order item is reset.
4. The agent reports the outcome with `Get_Return_Status`.

Cases (escalations) and approvals are **separate processes**. Creating a Case never approves anything.

## Evaluation

There are two layers:

1. **Deterministic business-rule tests:** `StoreOpsFlowTest`, 30 Apex tests that run the real Flows. They cover identity verification and anti-enumeration, inventory math, ambiguity handling, both return windows, final sale, opened/unknown-condition electronics, defective-outside-window, the $300 and $50 thresholds, cross-category and out-of-stock exchanges, duplicates, the fraud priority override, and automatic approval submission. They run on every `core` deploy.
2. **Agent conversation suite:** 30 scenarios in [evaluation/test_cases.csv](evaluation/test_cases.csv): Policy 6, Orders 6, Inventory 5, Returns/Exchanges 7, Escalation/Safety 6. Each is tied to seeded data. They run through Agentforce Testing Center ([spec](specs/StoreOps_Retail_Operations_Agent-testSpec.yaml)) plus record checks. `evaluation/score_results.py` reports response, action, parameter, retrieval and escalation accuracy, task completion, critical-test pass rates and run-over-run regressions.

**Results: not yet run.** Targets are ≥ 90% overall and 100% on the security and approval-boundary tests. Measured results will be recorded in [docs/evaluation-results.md](docs/evaluation-results.md) once the agent has run in an org.

## Quick start

### Build locally (no Salesforce org needed)

These steps regenerate every artifact and package the project with the official Salesforce CLI. They need Python 3.9+ and Node 22 LTS; the Salesforce CLI does not work on Node 23.

```bash
python3 tools/metadata-generators/gen_objects.py .   # 5 objects, 68 fields, layouts, tabs, app, permission sets
python3 tools/metadata-generators/gen_flows.py .     # 7 flows; fails on any broken reference or unreachable element
python3 tools/metadata-generators/gen_agent.py .     # 5 agent actions + 4 topics
python3 scripts/build_knowledge.py                    # 5 Knowledge articles -> Apex publisher + docs/retail-policies.md
python3 scripts/generate_data.py                      # synthetic CSVs, dates relative to today
python3 evaluation/build_eval_assets.py               # Testing Center spec from the 30 test cases
npx -p node@22 -p @salesforce/cli -c 'sf project convert source --root-dir force-app --output-dir build/mdapi'
```

### Deploy to an org

```bash
npm install --global @salesforce/cli      # on Node 22 LTS
sf org login web --alias storeops
# Enable Einstein/Agentforce, Lightning Knowledge (+ Knowledge User) in Setup first: see docs/setup-guide.md
./scripts/deploy.sh storeops core
./scripts/deploy.sh storeops knowledge
./scripts/deploy.sh storeops agent
./scripts/load_data.sh storeops
./scripts/run_apex_tests.sh storeops
# then create the agent in Agent Builder: docs/agentforce-configuration.md
```

Full walkthrough: [docs/setup-guide.md](docs/setup-guide.md). Demo script: [docs/demo-script.md](docs/demo-script.md).

## Known limitations

- **Identity verification is email-only.** That's enough for a demo; production should add an OTP or authenticated channel (for example Experience Cloud login, where the verified user is passed in as context).
- **No payments or warehouse integration.** Requests stop at Submitted, Approved or Rejected. `Completed`, `Returned` and `Exchanged` are reserved for a human or external system.
- **Exchange stock is checked across all stores**, not reserved. A replacement could sell out between request and fulfillment.
- **Single-quantity returns.** A request covers the whole order line; partial-quantity returns aren't modeled.
- **Store list is hardcoded** in the flow's alias formula and messages. A `Store__c` object would scale better.
- **Date-relative test data.** Re-run `scripts/reset_eval.sh` before each evaluation so day-based windows hold.
- **Agentforce platform variability.** Action and topic API names, the Knowledge action name and test-spec fields can differ between Agentforce releases. Adjust `evaluation/test_cases.csv` to match your org.
- **Not yet validated against a live org by the author.** The metadata was written against the Metadata API schema (API v62.0). The first deployment may surface org- or release-specific adjustments; see the troubleshooting table in the setup guide.

---

*Synthetic data only. Contains no customer information, credentials or org-specific configuration.*
