# Demo Script (2–3 minute video)

Before recording, run `./scripts/reset_eval.sh storeops`. Open Agent Builder's conversation preview with the plan tracer visible, and open the StoreOps app in a second tab to show the records.

## Demo 1: Policy retrieval (about 30 s)

> **User:** Can I return opened electronics?

Show:
- The plan tracer selects **Policy Assistant** → *Answer Questions with Knowledge*.
- The reply cites the **StoreOps Return Policy**: 15-day window, and opened electronics require approval by a StoreOps employee.
- The agent doesn't promise the return will be accepted.

## Demo 2: Order lookup with identity verification (about 40 s)

> **User:** Where is order ORD-1042?
> **Agent:** *(asks for the email on the order)*
> **User:** jordan.lee@example.com
> **Agent:** *(generic "no matching order" message, nothing disclosed)*
> **User:** Sorry, it's alex.rivera@example.com

Show:
- No action runs until the email is provided.
- With the wrong email, `Get_Order_Details` returns `outSuccess = false` and no data.
- With the right email, the agent reports **Shipped**, tracking **TRK12345**, the estimated delivery, and the items. Open the `ORD-1042` record to show it matches.

## Demo 3: Inventory and exchange (about 45 s)

> **User:** I need to exchange my black tee from order ORD-1005 for a size L. My email is ethan.brooks@example.com. It's unopened, just too small.

Show:
- `Check_Inventory` (SO-TEE-BLK-L → 5 available in Los Angeles), then `Process_Return_Exchange` (Exchange, replacement SO-TEE-BLK-L).
- The reply gives the request number **RR-xxxxx**, status *Submitted*.
- In Salesforce: the new Return Request (Exchange, Replacement Product = Tee L) and the order item's Return Status = *Exchange Requested*.
- Optional: ask for XL instead on ORD-1006. The agent explains XL is out of stock everywhere (3 on hand, 3 reserved).

## Demo 4: Human escalation for a $450 defective item (about 45 s)

> **User:** My Galaxy Tab from order ORD-1008 is defective, the screen flickers. I want a refund now. Email grace.thompson@example.com.

Show:
- `Process_Return_Exchange` returns **Pending Approval** with `outEscalationRecommended = true`. The item is $449.99 and was delivered 40 days ago, but defective items are reviewed regardless of the window.
- The agent then calls `Escalate_To_Case` and gives the **Case number**. It says a StoreOps employee will review and that no refund is approved yet.
- In Salesforce: the Return Request is *Pending Review* with an **approval history** entry (auto-submitted to *StoreOps Returns Approvers*). The Case is in the *StoreOps Escalations* queue with the order, request number, reason and recommendation filled in.
- Approve the request as the manager. Back in the chat, ask *"What's the status of RR-xxxxx? Email grace.thompson@example.com"*. `Get_Return_Status` reports **Approved**.

## Closing shot (about 10 s)

Show the Apex test run (`StoreOpsFlowTest`, all passing). Mention that the business rules are enforced in Flow and tested without the LLM.
