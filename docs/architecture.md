# Architecture

## System overview

```mermaid
flowchart LR
    U[Customer / Store associate] -->|natural language| A

    subgraph SF[Salesforce org]
        A[Agentforce agent<br/>StoreOps Retail Operations Agent]
        subgraph T[Topics / Subagents]
            T1[Policy Assistant]
            T2[Order Management]
            T3[Inventory Management]
            T4[Returns and Escalations]
        end
        A --> T1 & T2 & T3 & T4

        T1 -->|Answer Questions with Knowledge| K[(Knowledge articles<br/>via Data Library)]
        T2 -->|action| F1[Flow: Get_Order_Details]
        T3 -->|action| F2[Flow: Check_Inventory]
        T4 -->|action| F2
        T4 -->|action| F3[Flow: Process_Return_Exchange]
        T4 -->|action| F4[Flow: Escalate_To_Case]
        T4 -->|action| F5[Flow: Get_Return_Status]

        F1 --> O[(Customer_Order__c<br/>Order_Item__c)]
        F2 --> P[(Product__c<br/>Inventory__c)]
        F3 --> O & P
        F3 -->|creates| R[(Return_Request__c)]
        F4 -->|creates| C[(Case)]
        F5 --> R

        R -->|record-triggered flow<br/>if Approval_Required__c| AP[Approval process<br/>Return_Request_Approval]
        AP -->|assigned to| Q1[[Queue: StoreOps Returns Approvers]]
        C -->|owner| Q2[[Queue: StoreOps Escalations]]
        AP -->|Approved / Rejected| R
    end

    Q1 --> H[Human employee]
    Q2 --> H
```

## Layers of control

| Layer | Responsibility | Can the LLM bypass it? |
|---|---|---|
| Agent and topic instructions | Choose a topic, collect inputs, phrase the reply, decide when to escalate | n/a (this layer *is* the LLM) |
| Action descriptions and input schemas | Tell the planner when to use each tool and which inputs are required | Partly; it is guidance |
| **Flows** | Identity verification, return windows, final sale, thresholds, stock and category checks, record creation | **No.** The decision is computed in Flow and returned as data. |
| **Record-triggered flow and approval process** | Every approval-required request is routed to a human | **No.** It runs on record insert, whatever the agent says. |
| **Permission sets** | The agent user can only run the 5 flows and has no direct object access | **No.** |

The guiding rule: **the LLM decides *what to ask and which tool to call*; Flows decide *what is allowed*.**

## Data model

```mermaid
erDiagram
    Contact ||--o{ Customer_Order__c : "Customer__c"
    Customer_Order__c ||--o{ Order_Item__c : "Order__c"
    Product__c ||--o{ Order_Item__c : "Product__c"
    Product__c ||--o{ Inventory__c : "Product__c"
    Order_Item__c ||--o{ Return_Request__c : "Order_Item__c"
    Product__c ||--o{ Return_Request__c : "Replacement_Product__c"
    Return_Request__c ||--o{ Case : "Related_Return_Request__c"
```

### Objects

| Object | Key fields | Notes |
|---|---|---|
| `Product__c` | `SKU__c` (ext ID), `Category__c`, `Price__c`, `Returnable__c`, `Final_Sale__c`, `Search_Keywords__c` | Keywords allow lookups like "Sony headphones" |
| `Inventory__c` | `Inventory_Key__c` (ext ID), `Product__c`, `Store_Location__c`, `Quantity_On_Hand__c`, `Quantity_Reserved__c`, **`Quantity_Available__c`** (formula) | Available = MAX(0, On Hand − Reserved). Flows read only this field. |
| `Customer_Order__c` | `Order_Number__c` (ext ID), `Customer_Email__c`, `Order_Status__c`, `Order_Date__c`, `Delivery_Date__c`, `Estimated_Delivery_Date__c`, `Tracking_Number__c`, `Total_Amount__c` | Return windows count from `Delivery_Date__c` |
| `Order_Item__c` | `Line_Key__c` (ext ID), `Order__c`, `Product__c`, `Quantity__c`, `Unit_Price__c`, `Return_Status__c`, plus formulas `Product_SKU__c`, `Product_Category__c`, `Product_Returnable__c` | Formulas keep Flows free of cross-object traversal |
| `Return_Request__c` | Auto-number `RR-#####`, `Order_Item__c`, `Request_Type__c`, `Reason__c`, `Item_Condition__c`, `Status__c`, `Decision__c`, `Decision_Explanation__c`, `Refund_Amount__c`, `Approval_Required__c`, `Replacement_Product__c`, `Price_Difference__c` | The audit trail for every policy decision, including rejections |
| `Case` (standard) | + `Escalation_Reason__c`, `Issue_Type__c`, `Related_Order_Number__c`, `Agent_Confidence__c`, `Approval_Required__c`, `Agent_Recommendation__c`, `Related_Return_Request__c`, `Escalated_By_Agent__c` | Human escalation |
| `Contact` (standard) | + `StoreOps_Customer_Id__c` (ext ID) | Customers |

### Return request lifecycle

```mermaid
stateDiagram-v2
    [*] --> Submitted: eligible, no approval needed
    [*] --> PendingReview: approval required (auto-submitted)
    [*] --> Rejected: policy violation (final sale, window, category)
    PendingReview --> Approved: manager approves
    PendingReview --> Rejected: manager rejects (item reset to Not Returned)
    Submitted --> Completed: item received + refund issued (human/external system)
    Approved --> Completed: item received + refund issued (human/external system)
```

The agent never sets `Completed`, `Returned` or `Exchanged`. Those states need a human or an external system to confirm the physical return and the payment.

## Deliberate deviations from the original plan

| Plan | Implementation | Why |
|---|---|---|
| `Quantity_Available__c` stored as a number next to `Quantity_Reserved__c` | `Quantity_On_Hand__c` and `Quantity_Reserved__c` are stored; `Quantity_Available__c` is a formula | Removes the "which field is the total?" ambiguity the plan warned about |
| No delivery date on the order | Added `Delivery_Date__c` and `Estimated_Delivery_Date__c` | Policy windows are "days from delivery"; lost-package logic needs the estimate |
| No final-sale flag | Added `Final_Sale__c` | Required by the return policy |
| `Process_Return_Exchange` had 6 inputs | Added optional `inItemCondition` | "Opened electronics" can't be enforced without knowing the condition. Blank is treated as opened (fails safe). |
| `Escalate_To_Case` had 6 inputs | Added optional recommendation, confidence, approval flag and return request number | Populates the required Case fields so an employee has full context |
| 4 Flows | 4 agent Flows + `Get_Return_Status` + 2 record-triggered Flows | Lets the agent report approval outcomes, and enforces approval routing outside the LLM |
| Currency outputs | Number(2) outputs | Agent action schemas handle Number reliably; values are identical |
| Separate "Customer" object | Standard `Contact` | Standard CRM practice; enables Case.ContactId linking |
