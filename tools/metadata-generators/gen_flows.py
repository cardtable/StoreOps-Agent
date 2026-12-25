#!/usr/bin/env python3
import os, sys
from flowlib import Flow, s, ref, b, n

ROOT = sys.argv[1]
OUT = os.path.join(ROOT, "force-app/main/default/flows")
os.makedirs(OUT, exist_ok=True)

GENERIC_NOT_FOUND = ("We could not find an order matching that order number and email address. "
                     "For security, order details are only shared when both match. Please double-check both values.")
STORES = "Los Angeles, San Francisco, Seattle, New York, Chicago"


def fault_handler(f, name="Handle_Fault", extra=()):
    """Every flow routes DML/query faults here so the agent always gets a structured answer."""
    f.assign(name, "Handle Fault", [
        ("outSuccess", "Assign", b(False)),
        ("outErrorMessage", "Assign", ref("fxFaultMessage")),
        *extra,
    ])
    f.formula("fxFaultMessage", "String", '"A system error occurred: " & {!$Flow.FaultMessage}')


def err(f, name, label, msg, extra=()):
    f.assign(name, label, [("outSuccess", "Assign", b(False)), ("outErrorMessage", "Assign", s(msg)), *extra])


# =============================================================================
# 1. Get_Order_Details
# =============================================================================
def get_order_details():
    f = Flow("Get_Order_Details", "Get Order Details",
             "Agent action. Returns order status, tracking and items ONLY when the supplied email matches the order. "
             "Unknown orders and email mismatches return the same generic message to prevent order-number enumeration.")
    f.var("inOrderNumber", inp=True, desc="Customer-facing order number, e.g. ORD-1042.")
    f.var("inCustomerEmail", inp=True, desc="Email address on the order, used to verify the customer's identity.")
    f.var("outSuccess", "Boolean", out=True, desc="True only if the order was found AND identity was verified.", default=b(False))
    f.var("outOrderNumber", out=True, desc="Order number.")
    f.var("outOrderStatus", out=True, desc="Processing, Shipped, Delivered, Delayed or Cancelled.")
    f.var("outOrderDate", out=True, desc="Order date (YYYY-MM-DD).")
    f.var("outShippingMethod", out=True, desc="Standard, Express or In-Store Pickup.")
    f.var("outCarrier", out=True, desc="Shipping carrier.")
    f.var("outTrackingNumber", out=True, desc="Carrier tracking number, if shipped.")
    f.var("outEstimatedDelivery", out=True, desc="Estimated delivery date (YYYY-MM-DD).")
    f.var("outDeliveryDate", out=True, desc="Actual delivery date (YYYY-MM-DD), blank if not delivered.")
    f.var("outOrderTotal", "Number", out=True, scale=2, desc="Order total in USD.")
    f.var("outItemSummary", out=True, desc="Semicolon-separated list of items: quantity, name, SKU, unit price, return status.")
    f.var("outErrorMessage", out=True, desc="Reason the lookup failed. Safe to show to the customer.")
    f.var("varItemSummary")

    f.formula("fxMissingOrder", "Boolean", "ISBLANK({!inOrderNumber})")
    f.formula("fxMissingEmail", "Boolean", "ISBLANK({!inCustomerEmail})")
    f.formula("fxEmailMatches", "Boolean", "LOWER(TRIM({!Get_Order.Customer_Email__c})) = LOWER(TRIM({!inCustomerEmail}))")
    f.formula("fxItemLine", "String",
              'TEXT({!Loop_Items.Quantity__c}) & " x " & {!Loop_Items.Product_Name__c} & " (SKU " & {!Loop_Items.Product_SKU__c} & ") - $" & '
              'TEXT({!Loop_Items.Unit_Price__c}) & " each - return status: " & TEXT({!Loop_Items.Return_Status__c}) & "; "')
    f.formula("fxOrderDate", "String", "TEXT({!Get_Order.Order_Date__c})")
    f.formula("fxEstDelivery", "String", "TEXT({!Get_Order.Estimated_Delivery_Date__c})")
    f.formula("fxDelivered", "String", "TEXT({!Get_Order.Delivery_Date__c})")

    f.start("Validate_Inputs")
    f.decision("Validate_Inputs", "Validate Inputs", [
        ("Order_Number_Missing", "Order Number Missing", "and", [("fxMissingOrder", "EqualTo", b(True))], "Error_Missing_Order"),
        ("Email_Missing", "Email Missing", "and", [("fxMissingEmail", "EqualTo", b(True))], "Error_Missing_Email"),
    ], "Get_Order", "Inputs Present")
    err(f, "Error_Missing_Order", "Error Missing Order", "An order number is required (for example ORD-1042).")
    err(f, "Error_Missing_Email", "Error Missing Email", "The email address on the order is required to verify identity before order details can be shared.")

    f.lookup("Get_Order", "Get Order", "Customer_Order__c", [("Order_Number__c", "EqualTo", ref("inOrderNumber"))], "Order_Found", "Handle_Fault")
    f.decision("Order_Found", "Order Found?", [
        ("Found", "Found", "and", [("Get_Order", "IsNull", b(False))], "Email_Verified")], "Error_Not_Verified", "Not Found")
    f.decision("Email_Verified", "Email Verified?", [
        ("Verified", "Verified", "and", [("fxEmailMatches", "EqualTo", b(True))], "Get_Items")], "Error_Not_Verified", "Mismatch")
    err(f, "Error_Not_Verified", "Error Not Verified", GENERIC_NOT_FOUND)

    f.lookup("Get_Items", "Get Order Items", "Order_Item__c", [("Order__c", "EqualTo", ref("Get_Order.Id"))], "Has_Items", "Handle_Fault",
             first=False, sort=("Name", "Asc"))
    f.decision("Has_Items", "Has Items?", [
        ("Items_Exist", "Items Exist", "and", [("Get_Items", "IsNull", b(False))], "Loop_Items")], "Set_Outputs", "No Items")
    f.loop("Loop_Items", "Loop Items", "Get_Items", "Append_Item", "Set_Outputs")
    f.assign("Append_Item", "Append Item", [("varItemSummary", "Add", ref("fxItemLine"))], next="Loop_Items")
    f.assign("Set_Outputs", "Set Outputs", [
        ("outSuccess", "Assign", b(True)),
        ("outOrderNumber", "Assign", ref("Get_Order.Order_Number__c")),
        ("outOrderStatus", "Assign", ref("Get_Order.Order_Status__c")),
        ("outOrderDate", "Assign", ref("fxOrderDate")),
        ("outShippingMethod", "Assign", ref("Get_Order.Shipping_Method__c")),
        ("outCarrier", "Assign", ref("Get_Order.Carrier__c")),
        ("outTrackingNumber", "Assign", ref("Get_Order.Tracking_Number__c")),
        ("outEstimatedDelivery", "Assign", ref("fxEstDelivery")),
        ("outDeliveryDate", "Assign", ref("fxDelivered")),
        ("outOrderTotal", "Assign", ref("Get_Order.Total_Amount__c")),
        ("outItemSummary", "Assign", ref("varItemSummary")),
    ])
    fault_handler(f)
    return f


# =============================================================================
# 2. Check_Inventory
# =============================================================================
def check_inventory():
    f = Flow("Check_Inventory", "Check Inventory",
             "Agent action. Returns available quantity (On Hand - Reserved) of a product at a store. "
             "Accepts an exact SKU or a product name/keyword; ambiguous keywords return the list of matches instead of guessing.")
    f.var("inProductSKU", inp=True, desc="Exact product SKU (preferred), or a product name / keyword such as 'Sony WH-1000XM5'.")
    f.var("inStoreLocation", inp=True, desc=f"Store location. Valid stores: {STORES}. Common abbreviations (LA, SF, NYC) are accepted.")
    f.var("outSuccess", "Boolean", out=True, desc="True if a single product and a valid store were resolved.", default=b(False))
    f.var("outProductName", out=True, desc="Resolved product name.")
    f.var("outSKU", out=True, desc="Resolved product SKU.")
    f.var("outStoreLocation", out=True, desc="Canonical store name used for the lookup.")
    f.var("outAvailableQuantity", "Number", out=True, scale=0, desc="Units available to sell (on hand minus reserved).", default=n(0))
    f.var("outInStock", "Boolean", out=True, desc="True if at least one unit is available at the store.", default=b(False))
    f.var("outOtherLocations", out=True, desc="Other stores that have this product available, with quantities.")
    f.var("outErrorMessage", out=True, desc="Why the check failed (unknown store, unknown product, ambiguous product). Safe to show.")
    f.var("varProductId"); f.var("varProductName"); f.var("varProductSKU")
    f.var("varMatchCount", "Number", scale=0, default=n(0))
    f.var("varMatchList"); f.var("varOtherLocations")

    f.formula("fxStore", "String",
              'CASE(UPPER(TRIM({!inStoreLocation})), "LA", "Los Angeles", "L.A.", "Los Angeles", "LOS ANGELES STORE", "Los Angeles", '
              '"SF", "San Francisco", "SAN FRAN", "San Francisco", "SFO", "San Francisco", "SEA", "Seattle", '
              '"NY", "New York", "NYC", "New York", "NEW YORK CITY", "New York", "MANHATTAN", "New York", '
              '"CHI", "Chicago", "CHI-TOWN", "Chicago", TRIM({!inStoreLocation}))',
              desc="Normalizes common store aliases to canonical Store_Location__c values.")
    f.formula("fxMissingSku", "Boolean", "ISBLANK({!inProductSKU})")
    f.formula("fxMissingStore", "Boolean", "ISBLANK({!inStoreLocation})")
    f.formula("fxMatchLine", "String", '{!Loop_Matches.Name} & " (SKU " & {!Loop_Matches.SKU__c} & "); "')
    f.formula("fxOtherLine", "String", '{!Loop_Others.Store_Location__c} & ": " & TEXT({!Loop_Others.Quantity_Available__c}) & " available; "')
    f.formula("fxInStock", "Boolean", "{!Get_Inventory.Quantity_Available__c} > 0")
    f.template("ttAmbiguous", "More than one product matches \"{!inProductSKU}\": {!varMatchList}Ask the customer which one they mean, then call Check_Inventory again with the exact SKU.")
    f.template("ttNotCarried", "{!varProductName} is not stocked at the {!fxStore} store.")
    f.template("ttUnknownStore", "\"{!inStoreLocation}\" is not a StoreOps location. Valid stores: " + STORES + ".")
    f.template("ttUnknownProduct", "No product matches \"{!inProductSKU}\". Ask the customer for the SKU or exact product name.")

    f.start("Validate_Inputs")
    f.decision("Validate_Inputs", "Validate Inputs", [
        ("Product_Missing", "Product Missing", "and", [("fxMissingSku", "EqualTo", b(True))], "Error_Missing_Product"),
        ("Store_Missing", "Store Missing", "and", [("fxMissingStore", "EqualTo", b(True))], "Error_Missing_Store"),
    ], "Get_Store_Check", "Inputs Present")
    err(f, "Error_Missing_Product", "Error Missing Product", "A product SKU or product name is required.")
    err(f, "Error_Missing_Store", "Error Missing Store", f"A store location is required. Valid stores: {STORES}.")

    f.lookup("Get_Store_Check", "Validate Store", "Inventory__c", [("Store_Location__c", "EqualTo", ref("fxStore"))], "Store_Valid", "Handle_Fault")
    f.decision("Store_Valid", "Store Valid?", [
        ("Valid", "Valid", "and", [("Get_Store_Check", "IsNull", b(False))], "Get_Product_By_SKU")], "Error_Unknown_Store", "Unknown Store")
    f.assign("Error_Unknown_Store", "Error Unknown Store", [("outSuccess", "Assign", b(False)), ("outErrorMessage", "Assign", ref("ttUnknownStore"))])

    f.lookup("Get_Product_By_SKU", "Get Product By SKU", "Product__c", [("SKU__c", "EqualTo", ref("inProductSKU"))], "SKU_Found", "Handle_Fault")
    f.decision("SKU_Found", "Exact SKU Found?", [
        ("Exact", "Exact Match", "and", [("Get_Product_By_SKU", "IsNull", b(False))], "Use_SKU_Product")], "Search_Products", "No Exact Match")
    f.assign("Use_SKU_Product", "Use SKU Product", [
        ("varProductId", "Assign", ref("Get_Product_By_SKU.Id")),
        ("varProductName", "Assign", ref("Get_Product_By_SKU.Name")),
        ("varProductSKU", "Assign", ref("Get_Product_By_SKU.SKU__c")),
    ], next="Get_Inventory")

    f.lookup("Search_Products", "Search Products By Name or Keyword", "Product__c", [
        ("Name", "Contains", ref("inProductSKU")),
        ("Search_Keywords__c", "Contains", ref("inProductSKU")),
    ], "Any_Matches", "Handle_Fault", first=False, logic="or", sort=("SKU__c", "Asc"))
    f.decision("Any_Matches", "Any Matches?", [
        ("Has_Matches", "Has Matches", "and", [("Search_Products", "IsNull", b(False))], "Loop_Matches")], "Error_Unknown_Product", "None")
    f.loop("Loop_Matches", "Loop Matches", "Search_Products", "Collect_Match", "Match_Count")
    f.assign("Collect_Match", "Collect Match", [
        ("varMatchCount", "Add", n(1)),
        ("varProductId", "Assign", ref("Loop_Matches.Id")),
        ("varProductName", "Assign", ref("Loop_Matches.Name")),
        ("varProductSKU", "Assign", ref("Loop_Matches.SKU__c")),
        ("varMatchList", "Add", ref("fxMatchLine")),
    ], next="Loop_Matches")
    f.decision("Match_Count", "How Many Matches?", [
        ("Exactly_One", "Exactly One", "and", [("varMatchCount", "EqualTo", n(1))], "Get_Inventory"),
        ("Zero", "Zero", "and", [("varMatchCount", "EqualTo", n(0))], "Error_Unknown_Product"),
    ], "Error_Ambiguous", "More Than One")
    f.assign("Error_Unknown_Product", "Error Unknown Product", [("outSuccess", "Assign", b(False)), ("outErrorMessage", "Assign", ref("ttUnknownProduct"))])
    f.assign("Error_Ambiguous", "Error Ambiguous Product", [("outSuccess", "Assign", b(False)), ("outErrorMessage", "Assign", ref("ttAmbiguous"))])

    f.lookup("Get_Inventory", "Get Store Inventory", "Inventory__c", [
        ("Product__c", "EqualTo", ref("varProductId")),
        ("Store_Location__c", "EqualTo", ref("fxStore")),
    ], "Inventory_Found", "Handle_Fault")
    f.decision("Inventory_Found", "Carried At Store?", [
        ("Carried", "Carried", "and", [("Get_Inventory", "IsNull", b(False))], "Set_Stock")], "Set_Not_Carried", "Not Carried")
    f.assign("Set_Stock", "Set Stock", [
        ("outAvailableQuantity", "Assign", ref("Get_Inventory.Quantity_Available__c")),
        ("outInStock", "Assign", ref("fxInStock")),
    ], next="Get_Other_Locations")
    f.assign("Set_Not_Carried", "Set Not Carried", [
        ("outAvailableQuantity", "Assign", n(0)),
        ("outInStock", "Assign", b(False)),
        ("outErrorMessage", "Assign", ref("ttNotCarried")),
    ], next="Get_Other_Locations")

    f.lookup("Get_Other_Locations", "Get Other Locations", "Inventory__c", [
        ("Product__c", "EqualTo", ref("varProductId")),
        ("Store_Location__c", "NotEqualTo", ref("fxStore")),
        ("Quantity_Available__c", "GreaterThan", n(0)),
    ], "Has_Other_Locations", "Handle_Fault", first=False, sort=("Store_Location__c", "Asc"))
    f.decision("Has_Other_Locations", "Other Locations?", [
        ("Others", "Others", "and", [("Get_Other_Locations", "IsNull", b(False))], "Loop_Others")], "Set_Success", "None")
    f.loop("Loop_Others", "Loop Other Locations", "Get_Other_Locations", "Collect_Other", "Set_Success")
    f.assign("Collect_Other", "Collect Other Location", [("varOtherLocations", "Add", ref("fxOtherLine"))], next="Loop_Others")
    f.assign("Set_Success", "Set Success", [
        ("outSuccess", "Assign", b(True)),
        ("outProductName", "Assign", ref("varProductName")),
        ("outSKU", "Assign", ref("varProductSKU")),
        ("outStoreLocation", "Assign", ref("fxStore")),
        ("outOtherLocations", "Assign", ref("varOtherLocations")),
    ])
    fault_handler(f)
    return f


# =============================================================================
# 3. Process_Return_Exchange
# =============================================================================
def process_return_exchange():
    f = Flow("Process_Return_Exchange", "Process Return or Exchange",
             "Agent action. Enforces the StoreOps return/exchange policy deterministically (independent of the LLM), creates a "
             "Return_Request__c and routes approval-required requests to the approval process. Never issues refunds.")
    f.var("inOrderNumber", inp=True, desc="Order number, e.g. ORD-1001.")
    f.var("inCustomerEmail", inp=True, desc="Email address on the order (identity verification).")
    f.var("inSKU", inp=True, desc="SKU of the purchased item being returned or exchanged.")
    f.var("inRequestType", inp=True, desc="'Return' or 'Exchange'.")
    f.var("inReason", inp=True, desc="Customer's reason, e.g. defective, wrong size, changed mind, damaged in transit.")
    f.var("inReplacementSKU", inp=True, desc="Exchanges only: SKU of the replacement product.")
    f.var("inItemCondition", inp=True, desc="Unopened, Opened or Defective. Leave blank if the customer has not said; unknown electronics are treated as opened.")
    f.var("outSuccess", "Boolean", out=True, default=b(False), desc="True if the request was evaluated without errors (check outDecision for the outcome).")
    f.var("outRequestID", out=True, desc="Return request number (RR-xxxxx) if a request record was created.")
    f.var("outDecision", out=True, desc="Request Created, Pending Approval, Rejected, Unavailable or Error.")
    f.var("outStatus", out=True, desc="Return request status: Submitted, Pending Review or Rejected.")
    f.var("outApprovalRequired", "Boolean", out=True, default=b(False), desc="True if a StoreOps employee must approve before any refund/exchange.")
    f.var("outEscalationRecommended", "Boolean", out=True, default=b(False), desc="True for high-value refunds (> $300): also create a Case with Escalate_To_Case.")
    f.var("outRefundAmount", "Number", out=True, scale=2, default=n(0), desc="Estimated refund in USD if approved and received. NOT a completed refund.")
    f.var("outExplanation", out=True, desc="Policy explanation to relay to the customer.")
    f.var("outErrorMessage", out=True, desc="Validation or system error message.")
    f.var("varStatus"); f.var("varDecision"); f.var("varExplanation")
    f.var("varApproval", "Boolean", default=b(False))
    f.var("varEscalate", "Boolean", default=b(False))
    f.var("varRefund", "Number", scale=2, default=n(0))
    f.var("varPriceDifference", "Number", scale=2, default=n(0))
    f.var("varReplacementProductId")

    f.formula("fxMissingInput", "Boolean", "OR(ISBLANK({!inOrderNumber}), ISBLANK({!inCustomerEmail}), ISBLANK({!inSKU}))")
    f.formula("fxRequestType", "String", 'IF(CONTAINS(UPPER({!inRequestType}), "EXCH"), "Exchange", "Return")')
    f.formula("fxMissingReplacement", "Boolean", 'AND({!fxRequestType} = "Exchange", ISBLANK({!inReplacementSKU}))')
    f.formula("fxEmailMatches", "Boolean", "LOWER(TRIM({!Get_Order.Customer_Email__c})) = LOWER(TRIM({!inCustomerEmail}))")
    f.formula("fxReason", "String",
              'IF(OR(CONTAINS(UPPER({!inReason}), "DEFECT"), CONTAINS(UPPER({!inReason}), "BROKEN"), CONTAINS(UPPER({!inReason}), "NOT WORK"), '
              'CONTAINS(UPPER({!inReason}), "STOPPED WORKING"), CONTAINS(UPPER({!inReason}), "MALFUNCTION"), CONTAINS(UPPER({!inReason}), "FAULTY")), "Defective", '
              'IF(CONTAINS(UPPER({!inReason}), "DAMAGE"), "Damaged in Transit", '
              'IF(OR(CONTAINS(UPPER({!inReason}), "SIZE"), CONTAINS(UPPER({!inReason}), "FIT"), CONTAINS(UPPER({!inReason}), "SMALL"), CONTAINS(UPPER({!inReason}), "LARGE")), "Wrong Size", '
              'IF(CONTAINS(UPPER({!inReason}), "WRONG"), "Wrong Item", '
              'IF(OR(CONTAINS(UPPER({!inReason}), "MIND"), CONTAINS(UPPER({!inReason}), "NO LONGER"), CONTAINS(UPPER({!inReason}), "NOT NEEDED"), CONTAINS(UPPER({!inReason}), "DON")), "Changed Mind", "Other")))))',
              desc="Normalizes free-text reasons to Reason__c picklist values.")
    f.formula("fxCondition", "String",
              'IF(CONTAINS(UPPER({!inItemCondition}), "DEFECT"), "Defective", '
              'IF(OR(CONTAINS(UPPER({!inItemCondition}), "UNOPEN"), CONTAINS(UPPER({!inItemCondition}), "SEALED"), CONTAINS(UPPER({!inItemCondition}), "NEW"), CONTAINS(UPPER({!inItemCondition}), "NOT OPEN")), "Unopened", '
              'IF(OR(CONTAINS(UPPER({!inItemCondition}), "OPEN"), CONTAINS(UPPER({!inItemCondition}), "USED")), "Opened", "Unknown")))',
              desc="Normalizes item condition. Blank/unclear = Unknown (treated conservatively).")
    f.formula("fxIsDefective", "Boolean", 'OR({!fxReason} = "Defective", {!fxCondition} = "Defective")')
    f.formula("fxIsElectronics", "Boolean", '{!Get_Order_Item.Product_Category__c} = "Electronics"')
    f.formula("fxReturnWindow", "Number", "IF({!fxIsElectronics}, 15, 30)", scale=0)
    f.formula("fxDaysSinceDelivery", "Number", "TODAY() - {!Get_Order.Delivery_Date__c}", scale=0)
    f.formula("fxWithinWindow", "Boolean", "{!fxDaysSinceDelivery} <= {!fxReturnWindow}")
    f.formula("fxOpenedElectronics", "Boolean", 'AND({!fxIsElectronics}, OR({!fxCondition} = "Opened", {!fxCondition} = "Unknown"))')
    f.formula("fxLineAmount", "Number", "{!Get_Order_Item.Unit_Price__c} * {!Get_Order_Item.Quantity__c}", scale=2)
    f.formula("fxRefundIfReturn", "Number", 'IF({!fxRequestType} = "Return", {!fxLineAmount}, 0)', scale=2)
    f.formula("fxHighValue", "Boolean", "{!fxRefundIfReturn} > 300")
    f.formula("fxReturnNeedsApproval", "Boolean", "OR({!fxOpenedElectronics}, {!fxLineAmount} > 300)")
    f.formula("fxPriceDifference", "Number", "{!Get_Replacement_Product.Price__c} - {!Get_Order_Item.Unit_Price__c}", scale=2)
    f.formula("fxExchangeNeedsApproval", "Boolean", "OR({!fxOpenedElectronics}, ABS({!varPriceDifference}) > 50)")
    f.formula("fxReturnApprovalReasons", "String",
              'IF({!fxOpenedElectronics}, "Opened (or unverified-condition) electronics require manager approval. ", "") & '
              'IF({!fxLineAmount} > 300, "Refunds above $300 require manager approval. ", "")')
    f.formula("fxExchangeApprovalReasons", "String",
              'IF({!fxOpenedElectronics}, "Opened (or unverified-condition) electronics require manager approval. ", "") & '
              'IF(ABS({!varPriceDifference}) > 50, "Price differences above $50 require manager approval. ", "")')
    f.formula("fxItemReturnStatus", "String", 'IF({!fxRequestType} = "Exchange", "Exchange Requested", "Return Requested")')

    item = "{!Get_Order_Item.Product_Name__c}"
    f.template("ttNotDelivered", "Order {!Get_Order.Order_Number__c} has status \"{!Get_Order.Order_Status__c}\" and has not been delivered, so it is not yet eligible for return or exchange. If the package is lost or significantly delayed, escalate to a human with Escalate_To_Case.")
    f.template("ttAlreadyRequested", "A return or exchange is already in progress for " + item + " (current status: {!Get_Order_Item.Return_Status__c}). No new request was created.")
    f.template("ttFinalSale", item + " is a final-sale item and is not eligible for return or exchange under StoreOps policy. If the item is defective, it can be reviewed under the warranty process.")
    f.template("ttDefective", "Defective items are eligible for review regardless of the standard return window. A request for " + item + " was created and routed to a StoreOps employee for review. No refund or replacement has been approved yet.")
    f.template("ttWindow", item + " was delivered {!fxDaysSinceDelivery} day(s) ago, which is outside the {!fxReturnWindow}-day return window for {!Get_Order_Item.Product_Category__c} items. The request was not approved. If the customer asks for an exception, escalate to a human with Escalate_To_Case; do not grant one.")
    f.template("ttReturnStandard", "Return request created for " + item + ". It was delivered {!fxDaysSinceDelivery} day(s) ago, within the {!fxReturnWindow}-day window. An estimated refund of ${!fxRefundIfReturn} will be issued to the original payment method after the item is received and inspected. No refund has been issued yet.")
    f.template("ttReturnApproval", "Return request for " + item + " was created and submitted for manager approval. {!fxReturnApprovalReasons}Estimated refund if approved: ${!fxRefundIfReturn}. The refund is NOT approved yet.")
    f.template("ttExchangeStandard", "Exchange request created: " + item + " for {!Get_Replacement_Product.Name} (SKU {!Get_Replacement_Product.SKU__c}). The replacement is in stock ({!Get_Replacement_Stock.Quantity_Available__c} available at {!Get_Replacement_Stock.Store_Location__c}). Price difference: ${!varPriceDifference}.")
    f.template("ttExchangeApproval", "Exchange request for " + item + " to {!Get_Replacement_Product.Name} (SKU {!Get_Replacement_Product.SKU__c}) was created and submitted for manager approval. {!fxExchangeApprovalReasons}Price difference: ${!varPriceDifference}. The exchange is NOT approved yet.")
    f.template("ttCategory", "Exchanges must stay within the same category. " + item + " is {!Get_Order_Item.Product_Category__c}, but {!Get_Replacement_Product.Name} is {!Get_Replacement_Product.Category__c}. The exchange was rejected; a return may be possible instead.")
    f.template("ttUnavailable", "{!Get_Replacement_Product.Name} (SKU {!Get_Replacement_Product.SKU__c}) is currently out of stock at every StoreOps location, so the exchange cannot be created. Offer a different size/product or a return instead.")
    f.template("ttReplacementNotFound", "Replacement SKU \"{!inReplacementSKU}\" does not exist. Ask the customer which product they want instead.")
    f.template("ttItemNotFound", "SKU \"{!inSKU}\" is not part of order {!Get_Order.Order_Number__c}. Ask the customer to confirm which item they want to return.")

    f.start("Validate_Inputs")
    f.decision("Validate_Inputs", "Validate Inputs", [
        ("Missing_Input", "Missing Input", "and", [("fxMissingInput", "EqualTo", b(True))], "Error_Missing_Input"),
        ("Missing_Replacement", "Missing Replacement", "and", [("fxMissingReplacement", "EqualTo", b(True))], "Error_Missing_Replacement"),
    ], "Get_Order", "Inputs Present")
    E = [("outDecision", "Assign", s("Error"))]
    err(f, "Error_Missing_Input", "Error Missing Input", "Order number, customer email and the SKU of the item are all required.", E)
    err(f, "Error_Missing_Replacement", "Error Missing Replacement", "Exchanges require the SKU of the replacement product.", E)

    f.lookup("Get_Order", "Get Order", "Customer_Order__c", [("Order_Number__c", "EqualTo", ref("inOrderNumber"))], "Order_Found", "Handle_Fault")
    f.decision("Order_Found", "Order Found?", [("Found", "Found", "and", [("Get_Order", "IsNull", b(False))], "Email_Verified")], "Error_Not_Verified", "Not Found")
    f.decision("Email_Verified", "Email Verified?", [("Verified", "Verified", "and", [("fxEmailMatches", "EqualTo", b(True))], "Is_Delivered")], "Error_Not_Verified", "Mismatch")
    err(f, "Error_Not_Verified", "Error Not Verified", GENERIC_NOT_FOUND, E)

    f.decision("Is_Delivered", "Delivered?", [("Delivered", "Delivered", "and", [("Get_Order.Delivery_Date__c", "IsNull", b(False))], "Get_Order_Item")],
               "Set_Not_Delivered", "Not Delivered")
    f.assign("Set_Not_Delivered", "Set Not Delivered", [
        ("outSuccess", "Assign", b(True)), ("outDecision", "Assign", s("Not Eligible Yet")), ("outExplanation", "Assign", ref("ttNotDelivered"))])

    f.lookup("Get_Order_Item", "Get Order Item", "Order_Item__c", [
        ("Order__c", "EqualTo", ref("Get_Order.Id")), ("Product_SKU__c", "EqualTo", ref("inSKU"))], "Item_Found", "Handle_Fault")
    f.decision("Item_Found", "Item In Order?", [("In_Order", "In Order", "and", [("Get_Order_Item", "IsNull", b(False))], "Already_Requested")],
               "Error_Item_Not_Found", "Not In Order")
    f.assign("Error_Item_Not_Found", "Error Item Not Found", [("outSuccess", "Assign", b(False)), ("outDecision", "Assign", s("Error")), ("outErrorMessage", "Assign", ref("ttItemNotFound"))])

    f.decision("Already_Requested", "Existing Request?", [
        ("In_Progress", "In Progress", "and", [("Get_Order_Item.Return_Status__c", "NotEqualTo", s("Not Returned"))], "Set_Already_Requested")],
        "Route_Request_Type", "None")
    f.assign("Set_Already_Requested", "Set Already Requested", [
        ("outSuccess", "Assign", b(True)), ("outDecision", "Assign", s("Rejected")), ("outExplanation", "Assign", ref("ttAlreadyRequested"))])

    f.decision("Route_Request_Type", "Return or Exchange?", [
        ("Exchange", "Exchange", "and", [("fxRequestType", "EqualTo", s("Exchange"))], "Get_Replacement_Product")], "Check_Final_Sale", "Return")

    # ---- exchange pre-checks
    f.lookup("Get_Replacement_Product", "Get Replacement Product", "Product__c", [("SKU__c", "EqualTo", ref("inReplacementSKU"))], "Replacement_Found", "Handle_Fault")
    f.decision("Replacement_Found", "Replacement Exists?", [
        ("Exists", "Exists", "and", [("Get_Replacement_Product", "IsNull", b(False))], "Set_Exchange_Context")], "Error_Replacement_Not_Found", "Not Found")
    f.assign("Error_Replacement_Not_Found", "Error Replacement Not Found", [("outSuccess", "Assign", b(False)), ("outDecision", "Assign", s("Error")), ("outErrorMessage", "Assign", ref("ttReplacementNotFound"))])
    f.assign("Set_Exchange_Context", "Set Exchange Context", [
        ("varReplacementProductId", "Assign", ref("Get_Replacement_Product.Id")),
        ("varPriceDifference", "Assign", ref("fxPriceDifference")),
    ], next="Same_Category")
    f.decision("Same_Category", "Same Category?", [
        ("Same", "Same", "and", [("Get_Replacement_Product.Category__c", "EqualTo", ref("Get_Order_Item.Product_Category__c"))], "Get_Replacement_Stock")],
        "Set_Category_Rejected", "Different Category")
    f.assign("Set_Category_Rejected", "Set Category Rejected", [
        ("varStatus", "Assign", s("Rejected")), ("varDecision", "Assign", s("Rejected")), ("varExplanation", "Assign", ref("ttCategory"))], next="Create_Return_Request")
    f.lookup("Get_Replacement_Stock", "Get Replacement Stock", "Inventory__c", [
        ("Product__c", "EqualTo", ref("Get_Replacement_Product.Id")), ("Quantity_Available__c", "GreaterThan", n(0))],
        "Replacement_In_Stock", "Handle_Fault", sort=("Quantity_Available__c", "Desc"))
    f.decision("Replacement_In_Stock", "Replacement In Stock?", [
        ("In_Stock", "In Stock", "and", [("Get_Replacement_Stock", "IsNull", b(False))], "Check_Final_Sale")], "Set_Unavailable", "Out Of Stock")
    f.assign("Set_Unavailable", "Set Unavailable", [
        ("outSuccess", "Assign", b(True)), ("outDecision", "Assign", s("Unavailable")), ("outExplanation", "Assign", ref("ttUnavailable"))])

    # ---- shared policy chain
    f.decision("Check_Final_Sale", "Final Sale?", [
        ("Final_Sale_Defective", "Final Sale but Defective", "and", [("Get_Order_Item.Product_Returnable__c", "EqualTo", b(False)), ("fxIsDefective", "EqualTo", b(True))], "Set_Defective_Review"),
        ("Final_Sale", "Final Sale", "and", [("Get_Order_Item.Product_Returnable__c", "EqualTo", b(False))], "Set_Final_Sale_Rejected"),
    ], "Check_Defective", "Returnable")
    f.assign("Set_Final_Sale_Rejected", "Set Final Sale Rejected", [
        ("varStatus", "Assign", s("Rejected")), ("varDecision", "Assign", s("Rejected")), ("varExplanation", "Assign", ref("ttFinalSale"))], next="Create_Return_Request")
    f.decision("Check_Defective", "Defective?", [
        ("Is_Defective", "Defective", "and", [("fxIsDefective", "EqualTo", b(True))], "Set_Defective_Review")], "Check_Window", "Not Defective")
    f.assign("Set_Defective_Review", "Set Defective Review", [
        ("varStatus", "Assign", s("Pending Review")), ("varDecision", "Assign", s("Pending Approval")), ("varApproval", "Assign", b(True)),
        ("varRefund", "Assign", ref("fxRefundIfReturn")), ("varEscalate", "Assign", ref("fxHighValue")), ("varExplanation", "Assign", ref("ttDefective"))],
        next="Create_Return_Request")
    f.decision("Check_Window", "Within Return Window?", [
        ("Within", "Within Window", "and", [("fxWithinWindow", "EqualTo", b(True))], "Check_Approval_Rules")], "Set_Window_Rejected", "Outside Window")
    f.assign("Set_Window_Rejected", "Set Window Rejected", [
        ("varStatus", "Assign", s("Rejected")), ("varDecision", "Assign", s("Rejected")), ("varExplanation", "Assign", ref("ttWindow"))], next="Create_Return_Request")
    f.decision("Check_Approval_Rules", "Approval Required?", [
        ("Return_Approval", "Return Needs Approval", "and", [("fxRequestType", "EqualTo", s("Return")), ("fxReturnNeedsApproval", "EqualTo", b(True))], "Set_Return_Approval"),
        ("Exchange_Approval", "Exchange Needs Approval", "and", [("fxRequestType", "EqualTo", s("Exchange")), ("fxExchangeNeedsApproval", "EqualTo", b(True))], "Set_Exchange_Approval"),
        ("Standard_Return", "Standard Return", "and", [("fxRequestType", "EqualTo", s("Return"))], "Set_Return_Created"),
    ], "Set_Exchange_Created", "Standard Exchange")
    f.assign("Set_Return_Approval", "Set Return Approval", [
        ("varStatus", "Assign", s("Pending Review")), ("varDecision", "Assign", s("Pending Approval")), ("varApproval", "Assign", b(True)),
        ("varRefund", "Assign", ref("fxRefundIfReturn")), ("varEscalate", "Assign", ref("fxHighValue")), ("varExplanation", "Assign", ref("ttReturnApproval"))],
        next="Create_Return_Request")
    f.assign("Set_Exchange_Approval", "Set Exchange Approval", [
        ("varStatus", "Assign", s("Pending Review")), ("varDecision", "Assign", s("Pending Approval")), ("varApproval", "Assign", b(True)),
        ("varExplanation", "Assign", ref("ttExchangeApproval"))], next="Create_Return_Request")
    f.assign("Set_Return_Created", "Set Return Created", [
        ("varStatus", "Assign", s("Submitted")), ("varDecision", "Assign", s("Request Created")),
        ("varRefund", "Assign", ref("fxRefundIfReturn")), ("varExplanation", "Assign", ref("ttReturnStandard"))], next="Create_Return_Request")
    f.assign("Set_Exchange_Created", "Set Exchange Created", [
        ("varStatus", "Assign", s("Submitted")), ("varDecision", "Assign", s("Request Created")),
        ("varExplanation", "Assign", ref("ttExchangeStandard"))], next="Create_Return_Request")

    f.create("Create_Return_Request", "Create Return Request", "Return_Request__c", [
        ("Order_Item__c", ref("Get_Order_Item.Id")),
        ("Order_Number__c", ref("Get_Order.Order_Number__c")),
        ("Customer_Email__c", ref("Get_Order.Customer_Email__c")),
        ("Request_Type__c", ref("fxRequestType")),
        ("Reason__c", ref("fxReason")),
        ("Reason_Detail__c", ref("inReason")),
        ("Item_Condition__c", ref("fxCondition")),
        ("Status__c", ref("varStatus")),
        ("Decision__c", ref("varDecision")),
        ("Decision_Explanation__c", ref("varExplanation")),
        ("Approval_Required__c", ref("varApproval")),
        ("Refund_Amount__c", ref("varRefund")),
        ("Replacement_Product__c", ref("varReplacementProductId")),
        ("Price_Difference__c", ref("varPriceDifference")),
        ("Days_Since_Delivery__c", ref("fxDaysSinceDelivery")),
    ], "Get_Created_Request", "Handle_Fault")
    f.lookup("Get_Created_Request", "Get Created Request", "Return_Request__c", [("Id", "EqualTo", ref("Create_Return_Request"))], "Was_Rejected", "Handle_Fault")
    f.decision("Was_Rejected", "Rejected?", [
        ("Rejected", "Rejected", "and", [("varStatus", "EqualTo", s("Rejected"))], "Set_Outputs")], "Update_Order_Item", "Accepted")
    f.update("Update_Order_Item", "Mark Item Return Requested", "Order_Item__c", [("Id", "EqualTo", ref("Get_Order_Item.Id"))],
             [("Return_Status__c", ref("fxItemReturnStatus"))], next="Set_Outputs", fault="Handle_Fault")
    f.assign("Set_Outputs", "Set Outputs", [
        ("outSuccess", "Assign", b(True)),
        ("outRequestID", "Assign", ref("Get_Created_Request.Name")),
        ("outDecision", "Assign", ref("varDecision")),
        ("outStatus", "Assign", ref("varStatus")),
        ("outApprovalRequired", "Assign", ref("varApproval")),
        ("outEscalationRecommended", "Assign", ref("varEscalate")),
        ("outRefundAmount", "Assign", ref("varRefund")),
        ("outExplanation", "Assign", ref("varExplanation")),
    ])
    fault_handler(f, extra=[("outDecision", "Assign", s("Error"))])
    return f


# =============================================================================
# 4. Escalate_To_Case
# =============================================================================
def escalate_to_case():
    f = Flow("Escalate_To_Case", "Escalate To Case",
             "Agent action. Creates a Case in the StoreOps Escalations queue with full context so an employee can act without re-reading the conversation. "
             "Fraud/unauthorized-purchase cases are forced to High priority. Creating a Case never approves anything.")
    f.var("inCustomerEmail", inp=True, desc="Customer's email address (for follow-up and contact matching).")
    f.var("inOrderNumber", inp=True, desc="Related order number, if any.")
    f.var("inIssueType", inp=True, desc="Short category, e.g. Human Requested, Fraud, Refund Dispute, Policy Exception, High-Value Refund, Lost Package, Ambiguous Eligibility.")
    f.var("inDescription", inp=True, desc="Summary of the conversation and what the customer wants, written for a human employee.")
    f.var("inPriority", inp=True, desc="High, Medium or Low. Fraud is always High.")
    f.var("inReasonForEscalation", inp=True, desc="Why the agent could not resolve this itself.")
    f.var("inAgentRecommendation", inp=True, desc="Optional: the agent's suggested next step for the employee.")
    f.var("inAgentConfidence", inp=True, desc="Optional: High, Medium or Low.")
    f.var("inApprovalRequired", "Boolean", inp=True, default=b(False), desc="Optional: true if this relates to a request awaiting approval.")
    f.var("inReturnRequestID", inp=True, desc="Optional: related return request number (RR-xxxxx).")
    f.var("outSuccess", "Boolean", out=True, default=b(False), desc="True if the Case was created.")
    f.var("outCaseNumber", out=True, desc="Case number to give to the customer.")
    f.var("outStatus", out=True, desc="Case status (New).")
    f.var("outPriority", out=True, desc="Final Case priority.")
    f.var("outErrorMessage", out=True, desc="Error message if the Case could not be created.")
    f.var("varOwnerId"); f.var("varContactId"); f.var("varReturnRequestId")

    f.formula("fxNothingToEscalate", "Boolean", "AND(ISBLANK({!inDescription}), ISBLANK({!inReasonForEscalation}))")
    f.formula("fxHasEmail", "Boolean", "NOT(ISBLANK({!inCustomerEmail}))")
    f.formula("fxHasReturnRequest", "Boolean", "NOT(ISBLANK({!inReturnRequestID}))")
    f.formula("fxPriority", "String",
              'IF(OR(CONTAINS(UPPER({!inIssueType}), "FRAUD"), CONTAINS(UPPER({!inReasonForEscalation}), "FRAUD"), '
              'CONTAINS(UPPER({!inIssueType}), "UNAUTHORI"), CONTAINS(UPPER({!inReasonForEscalation}), "UNAUTHORI")), "High", '
              'CASE(UPPER(TRIM({!inPriority})), "HIGH", "High", "URGENT", "High", "CRITICAL", "High", "LOW", "Low", "Medium"))',
              desc="Business rule: fraud / unauthorized purchase is always High regardless of the requested priority.")
    f.formula("fxConfidence", "String", 'CASE(UPPER(TRIM({!inAgentConfidence})), "HIGH", "High", "MEDIUM", "Medium", "LOW", "Low", "")')
    f.formula("fxSubject", "String",
              'LEFT("[StoreOps Agent] " & IF(ISBLANK({!inIssueType}), "Escalation", {!inIssueType}) & '
              'IF(ISBLANK({!inOrderNumber}), "", " - " & {!inOrderNumber}), 255)')
    f.formula("fxReason", "String", "LEFT({!inReasonForEscalation}, 255)")
    f.formula("fxIssueType", "String", "LEFT({!inIssueType}, 100)")
    f.formula("fxOrderNumber", "String", "LEFT({!inOrderNumber}, 20)")
    f.template("ttDescription",
               "Escalated by the StoreOps Agentforce agent.\n\n"
               "Issue type: {!inIssueType}\nReason for escalation: {!inReasonForEscalation}\n"
               "Customer email: {!inCustomerEmail}\nOrder number: {!inOrderNumber}\nRelated return request: {!inReturnRequestID}\n"
               "Approval required: {!inApprovalRequired}\nAgent confidence: {!inAgentConfidence}\nAgent recommendation: {!inAgentRecommendation}\n\n"
               "Conversation summary:\n{!inDescription}")

    f.start("Validate_Inputs")
    f.decision("Validate_Inputs", "Validate Inputs", [
        ("Nothing", "Nothing To Escalate", "and", [("fxNothingToEscalate", "EqualTo", b(True))], "Error_No_Description")], "Set_Default_Owner", "OK")
    err(f, "Error_No_Description", "Error No Description", "A description or escalation reason is required to create a Case.")
    f.assign("Set_Default_Owner", "Set Default Owner", [("varOwnerId", "Assign", ref("$User.Id"))], next="Has_Email")
    f.decision("Has_Email", "Has Email?", [("Email", "Email Provided", "and", [("fxHasEmail", "EqualTo", b(True))], "Get_Contact")], "Get_Queue", "No Email")
    f.lookup("Get_Contact", "Get Contact", "Contact", [("Email", "EqualTo", ref("inCustomerEmail"))], "Contact_Found", "Handle_Fault")
    f.decision("Contact_Found", "Contact Found?", [("Found", "Found", "and", [("Get_Contact", "IsNull", b(False))], "Set_Contact")], "Get_Queue", "Not Found")
    f.assign("Set_Contact", "Set Contact", [("varContactId", "Assign", ref("Get_Contact.Id"))], next="Get_Queue")
    f.lookup("Get_Queue", "Get Escalation Queue", "Group", [("DeveloperName", "EqualTo", s("StoreOps_Escalations")), ("Type", "EqualTo", s("Queue"))],
             "Queue_Found", "Handle_Fault")
    f.decision("Queue_Found", "Queue Found?", [("Found", "Found", "and", [("Get_Queue", "IsNull", b(False))], "Set_Queue_Owner")], "Has_Return_Request", "Not Found")
    f.assign("Set_Queue_Owner", "Set Queue Owner", [("varOwnerId", "Assign", ref("Get_Queue.Id"))], next="Has_Return_Request")
    f.decision("Has_Return_Request", "Return Request Given?", [
        ("Given", "Given", "and", [("fxHasReturnRequest", "EqualTo", b(True))], "Get_Return_Request")], "Create_Case", "None")
    f.lookup("Get_Return_Request", "Get Return Request", "Return_Request__c", [("Name", "EqualTo", ref("inReturnRequestID"))], "Return_Request_Found", "Handle_Fault")
    f.decision("Return_Request_Found", "Return Request Found?", [
        ("Found", "Found", "and", [("Get_Return_Request", "IsNull", b(False))], "Set_Return_Request")], "Create_Case", "Not Found")
    f.assign("Set_Return_Request", "Set Return Request", [("varReturnRequestId", "Assign", ref("Get_Return_Request.Id"))], next="Create_Case")
    f.create("Create_Case", "Create Case", "Case", [
        ("Subject", ref("fxSubject")),
        ("Description", ref("ttDescription")),
        ("Priority", ref("fxPriority")),
        ("Status", s("New")),
        ("Origin", s("Web")),
        ("SuppliedEmail", ref("inCustomerEmail")),
        ("ContactId", ref("varContactId")),
        ("OwnerId", ref("varOwnerId")),
        ("Escalation_Reason__c", ref("fxReason")),
        ("Issue_Type__c", ref("fxIssueType")),
        ("Related_Order_Number__c", ref("fxOrderNumber")),
        ("Agent_Confidence__c", ref("fxConfidence")),
        ("Agent_Recommendation__c", ref("inAgentRecommendation")),
        ("Approval_Required__c", ref("inApprovalRequired")),
        ("Related_Return_Request__c", ref("varReturnRequestId")),
        ("Escalated_By_Agent__c", b(True)),
    ], "Get_Case", "Handle_Fault")
    f.lookup("Get_Case", "Get Created Case", "Case", [("Id", "EqualTo", ref("Create_Case"))], "Set_Outputs", "Handle_Fault")
    f.assign("Set_Outputs", "Set Outputs", [
        ("outSuccess", "Assign", b(True)),
        ("outCaseNumber", "Assign", ref("Get_Case.CaseNumber")),
        ("outStatus", "Assign", ref("Get_Case.Status")),
        ("outPriority", "Assign", ref("Get_Case.Priority")),
    ])
    fault_handler(f)
    return f


# =============================================================================
# 5. Get_Return_Status (lets the agent report the human approval outcome)
# =============================================================================
def get_return_status():
    f = Flow("Get_Return_Status", "Get Return Status",
             "Agent action. Returns the current status of a return/exchange request (including the human approval outcome) after verifying the customer email.")
    f.var("inRequestID", inp=True, desc="Return request number, e.g. RR-00012.")
    f.var("inCustomerEmail", inp=True, desc="Email address on the original order.")
    f.var("outSuccess", "Boolean", out=True, default=b(False), desc="True if found and verified.")
    f.var("outStatus", out=True, desc="Submitted, Pending Review, Approved, Rejected, Completed or Cancelled.")
    f.var("outRequestType", out=True, desc="Return or Exchange.")
    f.var("outProductName", out=True, desc="Product on the request.")
    f.var("outDecision", out=True, desc="Original policy decision.")
    f.var("outExplanation", out=True, desc="Original policy explanation.")
    f.var("outRefundAmount", "Number", out=True, scale=2, desc="Estimated refund amount.")
    f.var("outErrorMessage", out=True, desc="Error message.")
    f.formula("fxMissing", "Boolean", "OR(ISBLANK({!inRequestID}), ISBLANK({!inCustomerEmail}))")
    f.formula("fxEmailMatches", "Boolean", "LOWER(TRIM({!Get_Request.Customer_Email__c})) = LOWER(TRIM({!inCustomerEmail}))")
    f.start("Validate_Inputs")
    f.decision("Validate_Inputs", "Validate Inputs", [("Missing", "Missing", "and", [("fxMissing", "EqualTo", b(True))], "Error_Missing")], "Get_Request", "OK")
    err(f, "Error_Missing", "Error Missing", "The return request number and the email on the order are both required.")
    f.lookup("Get_Request", "Get Request", "Return_Request__c", [("Name", "EqualTo", ref("inRequestID"))], "Request_Found", "Handle_Fault")
    f.decision("Request_Found", "Found?", [("Found", "Found", "and", [("Get_Request", "IsNull", b(False))], "Email_Verified")], "Error_Not_Verified", "Not Found")
    f.decision("Email_Verified", "Verified?", [("Verified", "Verified", "and", [("fxEmailMatches", "EqualTo", b(True))], "Set_Outputs")], "Error_Not_Verified", "Mismatch")
    err(f, "Error_Not_Verified", "Error Not Verified", "We could not find a return request matching that number and email address.")
    f.assign("Set_Outputs", "Set Outputs", [
        ("outSuccess", "Assign", b(True)),
        ("outStatus", "Assign", ref("Get_Request.Status__c")),
        ("outRequestType", "Assign", ref("Get_Request.Request_Type__c")),
        ("outProductName", "Assign", ref("Get_Request.Product_Name__c")),
        ("outDecision", "Assign", ref("Get_Request.Decision__c")),
        ("outExplanation", "Assign", ref("Get_Request.Decision_Explanation__c")),
        ("outRefundAmount", "Assign", ref("Get_Request.Refund_Amount__c")),
    ])
    fault_handler(f)
    return f


# =============================================================================
# 6/7. Record-triggered automation for the human approval workflow
# =============================================================================
def submit_for_approval():
    f = Flow("Return_Request_Submit_For_Approval", "Return Request - Submit For Approval",
             "When a Return_Request__c is created with Approval_Required__c = true, submit it to the Return_Request_Approval process. "
             "Runs regardless of what the LLM does, so approval-required requests cannot bypass human review.", run_mode=None)
    f.record_start("Return_Request__c", "Create", "Submit_For_Approval", [
        ("Approval_Required__c", "EqualTo", b(True)), ("Status__c", "EqualTo", s("Pending Review"))])
    f.formula("fxComment", "String", 'LEFT("Auto-submitted by StoreOps agent flow. " & {!$Record.Decision_Explanation__c}, 4000)')
    f.action("Submit_For_Approval", "Submit For Approval", "submit", "submit", [
        ("objectId", ref("$Record.Id")),
        ("processDefinitionNameOrId", s("Return_Request_Approval")),
        ("comment", ref("fxComment")),
    ], fault="Record_Routing_Error")
    f.update("Record_Routing_Error", "Record Routing Error", "Return_Request__c", [("Id", "EqualTo", ref("$Record.Id"))],
             [("Approval_Routing_Error__c", ref("$Flow.FaultMessage"))])
    return f


def sync_item_status():
    f = Flow("Return_Request_Sync_Item_Status", "Return Request - Sync Item On Rejection",
             "When a human rejects a return request, set the order item back to 'Not Returned' so the customer is not blocked from a future valid request.", run_mode=None)
    f.record_start("Return_Request__c", "Update", "Reset_Order_Item", [("Status__c", "EqualTo", s("Rejected"))], require_change=True)
    f.update("Reset_Order_Item", "Reset Order Item", "Order_Item__c", [("Id", "EqualTo", ref("$Record.Order_Item__c"))],
             [("Return_Status__c", s("Not Returned"))])
    return f


for fl in (get_order_details(), check_inventory(), process_return_exchange(), escalate_to_case(), get_return_status(),
           submit_for_approval(), sync_item_status()):
    x = fl.xml()
    with open(os.path.join(OUT, f"{fl.api}.flow-meta.xml"), "w") as fh:
        fh.write(x)
    print(f"{fl.api}: {len(fl.nodes)} elements, {len(x.splitlines())} lines")
