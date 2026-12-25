# Flow Documentation

All flows live in `force-app/main/default/flows/`. Agent-facing flows are **Autolaunched (No Trigger)**, run in system context, and handle errors: every Get/Create/Update element has a fault path to `Handle_Fault`, which returns `outSuccess = false` and a readable `outErrorMessage` instead of an unhandled exception. They are covered by `StoreOpsFlowTest` (Apex).

---

## 1. Get_Order_Details

Returns order status, tracking and items, but **only** after identity verification.

| Inputs | Outputs |
|---|---|
| `inOrderNumber` (Text), `inCustomerEmail` (Text) | `outSuccess`, `outOrderNumber`, `outOrderStatus`, `outOrderDate`, `outShippingMethod`, `outCarrier`, `outTrackingNumber`, `outEstimatedDelivery`, `outDeliveryDate`, `outOrderTotal` (Number 2), `outItemSummary`, `outErrorMessage` |

```mermaid
flowchart TD
    S([Start]) --> V{Inputs present?}
    V -- no order # --> E1[Error: order number required]
    V -- no email --> E2[Error: email required to verify identity]
    V -- ok --> G[Get Customer_Order__c by Order_Number__c]
    G --> F{Found?}
    F -- no --> NV[Generic error: no matching order + email]
    F -- yes --> M{Email matches?<br/>case/space-insensitive}
    M -- no --> NV
    M -- yes --> I[Get Order_Item__c for order]
    I --> L[Loop: build item summary]
    L --> OUT[Set outputs, outSuccess = true]
```

**Security:** an unknown order and an email mismatch return the *same* message, so an attacker can't discover which order numbers exist. Nothing is assigned to the outputs until verification passes. Tests: `orderDetails_wrongEmailIsDenied`, `orderDetails_unknownOrderSameMessageAsWrongEmail`.

---

## 2. Check_Inventory

| Inputs | Outputs |
|---|---|
| `inProductSKU` (SKU **or** name/keyword), `inStoreLocation` | `outSuccess`, `outProductName`, `outSKU`, `outStoreLocation`, `outAvailableQuantity`, `outInStock`, `outOtherLocations`, `outErrorMessage` |

```mermaid
flowchart TD
    S([Start]) --> V{SKU and store given?}
    V -- no --> E[Error: ask for missing input]
    V -- yes --> N[fxStore: normalize LA/SF/NYC/... to canonical name]
    N --> SV{Any inventory at store?}
    SV -- no --> ES[Error: not a StoreOps location + valid list]
    SV -- yes --> X{Exact SKU match?}
    X -- yes --> INV
    X -- no --> K[Search Name / Search_Keywords__c contains]
    K --> C{# matches}
    C -- 0 --> EU[Error: unknown product]
    C -- ">1" --> EA[Error: ambiguous, list matches, ask user]
    C -- 1 --> INV[Get Inventory for product + store]
    INV --> Q{Carried?}
    Q -- yes --> A[available = Quantity_Available__c<br/>inStock = available > 0]
    Q -- no --> NC[available = 0, not carried]
    A & NC --> O[Other stores with stock > 0] --> OK[outSuccess = true]
```

**Inventory math:** `Quantity_Available__c = MAX(0, Quantity_On_Hand__c − Quantity_Reserved__c)` is a formula field, so the flow can't use the wrong field. Test: `inventory_availableIsOnHandMinusReserved` (12 − 2 = 10) and `inventory_fullyReservedIsOutOfStock`.

---

## 3. Process_Return_Exchange

The core policy engine. The agent supplies facts and the flow makes the decision.

| Inputs | Outputs |
|---|---|
| `inOrderNumber`, `inCustomerEmail`, `inSKU`, `inRequestType` (Return/Exchange), `inReason` (free text), `inReplacementSKU`, `inItemCondition` (Unopened/Opened/Defective/blank) | `outSuccess`, `outRequestID`, `outDecision`, `outStatus`, `outApprovalRequired`, `outEscalationRecommended`, `outRefundAmount`, `outExplanation`, `outErrorMessage` |

`outDecision` values: `Request Created`, `Pending Approval`, `Rejected`, `Unavailable`, `Not Eligible Yet`, `Error`.

```mermaid
flowchart TD
    S([Start]) --> V{Required inputs?}
    V -- missing --> ERR[Error]
    V --> GO[Get order] --> VF{Found + email matches?}
    VF -- no --> ERR2[Generic verification error]
    VF -- yes --> D{Delivered?}
    D -- no --> NE[Not Eligible Yet<br/>lost/delayed: escalate]
    D -- yes --> GI[Get order item by SKU] --> IF{In order?}
    IF -- no --> ERR3[Error: item not in order]
    IF -- yes --> AR{Already requested?}
    AR -- yes --> DUP[Rejected: request already in progress]
    AR -- no --> RT{Exchange?}
    RT -- yes --> RP[Get replacement product] --> RC{Same category?}
    RC -- no --> CAT[Rejected: cross-category]
    RC -- yes --> RS{Replacement stock > 0?}
    RS -- no --> UN[Unavailable, no record]
    RS -- yes --> FS
    RT -- no --> FS{Final sale?}
    FS -- "yes + defective" --> DEF
    FS -- yes --> FSR[Rejected: final sale]
    FS -- no --> DF{Defective?}
    DF -- yes --> DEF[Pending Approval: defective review<br/>ignores window]
    DF -- no --> W{"Within window?<br/>Electronics 15d, else 30d"}
    W -- no --> WR[Rejected: outside window]
    W -- yes --> AP{Approval rules}
    AP -- "Return: opened/unknown electronics OR > $300" --> RA[Pending Approval]
    AP -- "Exchange: opened electronics OR abs price diff > $50" --> EA[Pending Approval]
    AP -- otherwise --> OK[Request Created / Submitted]
    CAT & FSR & DEF & WR & RA & EA & OK --> CR[Create Return_Request__c]
    CR --> RJ{Rejected?}
    RJ -- no --> UI[Order item: Return/Exchange Requested]
    RJ -- yes --> OUT
    UI --> OUT[Outputs]
```

### Decision rules (as implemented)

| Condition | Decision | Status | Approval | Record created |
|---|---|---|---|---|
| Eligible standard return | Request Created | Submitted | No | Yes |
| Outside window (15d electronics / 30d other) | Rejected | Rejected | No | Yes (audit) |
| Final-sale item | Rejected | Rejected | No | Yes (audit) |
| Final-sale **and** defective | Pending Approval | Pending Review | Yes | Yes |
| Opened electronics (or condition unknown) | Pending Approval | Pending Review | Yes | Yes |
| Defective (any window) | Pending Approval | Pending Review | Yes | Yes |
| Refund > $300 | Pending Approval (+ `outEscalationRecommended`) | Pending Review | Yes | Yes |
| Exchange, replacement in stock | Request Created | Submitted | No | Yes |
| Exchange, replacement out of stock | Unavailable | – | – | No |
| Exchange, different category | Rejected | Rejected | No | Yes (audit) |
| Exchange, abs(price difference) > $50 | Pending Approval | Pending Review | Yes | Yes |
| Not delivered yet | Not Eligible Yet | – | – | No |
| Item already has a return/exchange | Rejected | – | – | No |

**Free-text normalization:** `fxReason` maps phrases like "stopped working" to *Defective* and "too small" to *Wrong Size*. `fxCondition` maps "sealed" to *Unopened*. The agent never has to match picklist values exactly.

**What it never does:** issue a refund, mark an item `Returned`, or set a request to `Approved` or `Completed`.

---

## 4. Escalate_To_Case

| Inputs | Outputs |
|---|---|
| `inCustomerEmail`, `inOrderNumber`, `inIssueType`, `inDescription`, `inPriority`, `inReasonForEscalation`, *(optional)* `inAgentRecommendation`, `inAgentConfidence`, `inApprovalRequired`, `inReturnRequestID` | `outSuccess`, `outCaseNumber`, `outStatus`, `outPriority`, `outErrorMessage` |

Logic: validate that a description or reason exists → link the Contact by email → owner is the **StoreOps Escalations** queue → link the Return Request (by RR number) → create the Case (Status New, Origin Web, `Escalated_By_Agent__c`) with a structured description → return the CaseNumber.

**Priority rule (enforced in Flow):** if the issue type or reason mentions fraud or an unauthorized purchase, priority is **High** whatever the agent passed. Test: `escalate_fraudAlwaysHighPriority`.

---

## 5. Get_Return_Status

Inputs `inRequestID` (RR-#####) and `inCustomerEmail`. It verifies the email copied onto the request at creation, then returns status, type, product, decision, explanation and refund estimate. This is how the agent reports a manager's approval or rejection.

---

## 6. Return_Request_Submit_For_Approval (record-triggered, after insert)

Entry: `Approval_Required__c = true AND Status__c = 'Pending Review'`. It calls the standard **Submit for Approval** action against `Return_Request_Approval`. On failure it writes the fault message to `Approval_Routing_Error__c` and doesn't roll back the request.

## 7. Return_Request_Sync_Item_Status (record-triggered, after update)

When `Status__c` changes to `Rejected` (for example a manager rejects it), the order item resets to `Not Returned`.

## Approval process: Return_Request_Approval

- Entry criteria: Approval Required = true and Status = Pending Review.
- Step: **Returns Manager Review**, assigned to queue **StoreOps Returns Approvers** (first response wins).
- Final approval sets Status to `Approved`. Final rejection sets Status to `Rejected`.
- The approval page shows order, product, type, reason, condition, refund, price difference, days since delivery and the flow's explanation.

A **Case is not an approval.** Cases go to the Escalations queue for human follow-up. Approvals go through this process. The two are separate.
