#!/usr/bin/env python3
"""Generates custom object / field / layout / list view / tab / permission set metadata
for the StoreOps project. Output goes straight into the SFDX project."""
import os, sys
from xml.sax.saxutils import escape

ROOT = sys.argv[1]
MAIN = os.path.join(ROOT, "force-app/main/default")
NS = 'xmlns="http://soap.sforce.com/2006/04/metadata"'
HDR = '<?xml version="1.0" encoding="UTF-8"?>\n'


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def tag(k, v, ind="    "):
    if isinstance(v, bool):
        v = "true" if v else "false"
    return f"{ind}<{k}>{escape(str(v))}</{k}>\n"


# ---------------------------------------------------------------- objects
OBJECTS = {
    "Product__c": dict(label="Product", plural="Products", name=("Product Name", "Text"),
                       desc="Catalog item sold by StoreOps Retail.", motif="Custom13: Box"),
    "Inventory__c": dict(label="Inventory", plural="Inventory Records", name=("Inventory Number", "AutoNumber", "INV-{00000}"),
                         desc="Stock position of one product at one store location.", motif="Custom13: Box"),
    "Customer_Order__c": dict(label="Customer Order", plural="Customer Orders", name=("Order Name", "Text"),
                              desc="A customer purchase (online or in store).", motif="Custom62: Chalkboard"),
    "Order_Item__c": dict(label="Order Item", plural="Order Items", name=("Order Item Number", "AutoNumber", "OI-{00000}"),
                          desc="A product line on a customer order.", motif="Custom13: Box"),
    "Return_Request__c": dict(label="Return Request", plural="Return Requests", name=("Return Request Number", "AutoNumber", "RR-{00000}"),
                              desc="A return or exchange request evaluated by the Process_Return_Exchange flow. Creating a request never issues a refund.",
                              motif="Custom53: Bell"),
}


def pick(values, default=None, restricted=True):
    return dict(values=values, default=default, restricted=restricted)

# (object, api, label, type, opts)
F = []
def f(obj, api, label, typ, desc="", **o):
    F.append((obj, api, label, typ, desc, o))

# Product
f("Product__c", "SKU__c", "SKU", "Text", "Unique stock keeping unit.", length=40, externalId=True, unique=True)
f("Product__c", "Category__c", "Category", "Picklist", "Product category. Drives return windows and exchange rules.", picklist=pick(["Electronics", "Clothing", "Household"]))
f("Product__c", "Price__c", "Price", "Currency", "Current list price.")
f("Product__c", "Returnable__c", "Returnable", "Checkbox", "Unchecked means the product can never be returned or exchanged.", default=True)
f("Product__c", "Final_Sale__c", "Final Sale", "Checkbox", "Final-sale items are non-returnable (defects are still reviewed).", default=False)
f("Product__c", "Brand__c", "Brand", "Text", length=60)
f("Product__c", "Size__c", "Size", "Text", "Apparel size, if applicable.", length=10)
f("Product__c", "Search_Keywords__c", "Search Keywords", "Text", "Lower-case keywords the Check_Inventory flow searches when no exact SKU is given.", length=255)

# Inventory
f("Inventory__c", "Inventory_Key__c", "Inventory Key", "Text", "External ID: SKU|Store.", length=80, externalId=True, unique=True)
f("Inventory__c", "Product__c", "Product", "Lookup", ref="Product__c", rel="Inventory_Records", rellabel="Inventory Records")
f("Inventory__c", "Store_Location__c", "Store Location", "Text", "Canonical store name, e.g. Los Angeles.", length=40)
f("Inventory__c", "Quantity_On_Hand__c", "Quantity On Hand", "Number", "Total physical units at the store.", precision=18, scale=0)
f("Inventory__c", "Quantity_Reserved__c", "Quantity Reserved", "Number", "Units held for pending orders/pickups.", precision=18, scale=0)
f("Inventory__c", "Quantity_Available__c", "Quantity Available", "FormulaNumber", "Available = On Hand - Reserved (never below 0). The ONLY field flows use for availability.",
  formula="MAX(0, Quantity_On_Hand__c - Quantity_Reserved__c)", precision=18, scale=0)
f("Inventory__c", "Product_SKU__c", "Product SKU", "FormulaText", formula="Product__r.SKU__c")
f("Inventory__c", "Product_Name__c", "Product Name", "FormulaText", formula="Product__r.Name")

# Customer Order
f("Customer_Order__c", "Order_Number__c", "Order Number", "Text", "Customer-facing order number, e.g. ORD-1042.", length=20, externalId=True, unique=True)
f("Customer_Order__c", "Customer__c", "Customer", "Lookup", ref="Contact", rel="Customer_Orders", rellabel="Customer Orders")
f("Customer_Order__c", "Customer_Email__c", "Customer Email", "Email", "Email used to verify identity before order details are disclosed.")
f("Customer_Order__c", "Customer_Name__c", "Customer Name", "Text", length=120)
f("Customer_Order__c", "Order_Status__c", "Order Status", "Picklist", picklist=pick(["Processing", "Shipped", "Delivered", "Delayed", "Cancelled"]))
f("Customer_Order__c", "Order_Date__c", "Order Date", "Date")
f("Customer_Order__c", "Ship_Date__c", "Ship Date", "Date")
f("Customer_Order__c", "Estimated_Delivery_Date__c", "Estimated Delivery Date", "Date")
f("Customer_Order__c", "Delivery_Date__c", "Delivery Date", "Date", "Actual delivery date. Return windows are measured from this date.")
f("Customer_Order__c", "Shipping_Method__c", "Shipping Method", "Picklist", picklist=pick(["Standard", "Express", "In-Store Pickup"]))
f("Customer_Order__c", "Carrier__c", "Carrier", "Text", length=40)
f("Customer_Order__c", "Tracking_Number__c", "Tracking Number", "Text", length=40)
f("Customer_Order__c", "Total_Amount__c", "Total Amount", "Currency")
f("Customer_Order__c", "Fulfillment_Location__c", "Fulfillment Location", "Text", "Online or the store that fulfilled the order.", length=40)

# Order Item
f("Order_Item__c", "Line_Key__c", "Line Key", "Text", "External ID: ORDER-LINE.", length=40, externalId=True, unique=True)
f("Order_Item__c", "Order__c", "Order", "Lookup", ref="Customer_Order__c", rel="Order_Items", rellabel="Order Items")
f("Order_Item__c", "Product__c", "Product", "Lookup", ref="Product__c", rel="Order_Items", rellabel="Order Items")
f("Order_Item__c", "Quantity__c", "Quantity", "Number", precision=18, scale=0)
f("Order_Item__c", "Unit_Price__c", "Unit Price", "Currency", "Price actually paid per unit.")
f("Order_Item__c", "Return_Status__c", "Return Status", "Picklist",
  "Requested values are set by the agent flow; Returned/Exchanged only by a human or warehouse system.",
  picklist=pick(["Not Returned", "Return Requested", "Exchange Requested", "Returned", "Exchanged"], default="Not Returned"))
f("Order_Item__c", "Order_Number__c", "Order Number", "FormulaText", formula="Order__r.Order_Number__c")
f("Order_Item__c", "Product_Name__c", "Product Name", "FormulaText", formula="Product__r.Name")
f("Order_Item__c", "Product_SKU__c", "Product SKU", "FormulaText", formula="Product__r.SKU__c")
f("Order_Item__c", "Product_Category__c", "Product Category", "FormulaText", formula="TEXT(Product__r.Category__c)")
f("Order_Item__c", "Product_Returnable__c", "Product Returnable", "FormulaCheckbox", "False when the product is non-returnable or final sale.",
  formula="AND(Product__r.Returnable__c, NOT(Product__r.Final_Sale__c))")
f("Order_Item__c", "Line_Total__c", "Line Total", "FormulaCurrency", formula="Unit_Price__c * Quantity__c")

# Return Request
f("Return_Request__c", "Order_Item__c", "Order Item", "Lookup", ref="Order_Item__c", rel="Return_Requests", rellabel="Return Requests")
f("Return_Request__c", "Order_Number__c", "Order Number", "Text", length=20)
f("Return_Request__c", "Customer_Email__c", "Customer Email", "Email", "Copied from the verified order; used to verify status lookups.")
f("Return_Request__c", "Request_Type__c", "Request Type", "Picklist", picklist=pick(["Return", "Exchange"]))
f("Return_Request__c", "Reason__c", "Reason", "Picklist", picklist=pick(["Defective", "Damaged in Transit", "Wrong Size", "Wrong Item", "Changed Mind", "Other"]))
f("Return_Request__c", "Reason_Detail__c", "Reason Detail", "LongTextArea", "Customer's own words.", length=2000, lines=3)
f("Return_Request__c", "Item_Condition__c", "Item Condition", "Picklist", picklist=pick(["Unopened", "Opened", "Defective", "Unknown"]))
f("Return_Request__c", "Status__c", "Status", "Picklist",
  "Submitted = eligible, awaiting item. Pending Review = in approval. Approved/Rejected set by approval process. Completed only after physical receipt + refund by a human/external system.",
  picklist=pick(["Submitted", "Pending Review", "Approved", "Rejected", "Completed", "Cancelled"]))
f("Return_Request__c", "Decision__c", "Decision", "Picklist", "Policy decision made by the flow.", picklist=pick(["Request Created", "Pending Approval", "Rejected"]))
f("Return_Request__c", "Decision_Explanation__c", "Decision Explanation", "LongTextArea", length=5000, lines=4)
f("Return_Request__c", "Refund_Amount__c", "Refund Amount", "Currency", "Estimated refund if approved/received. Not a payment record.")
f("Return_Request__c", "Approval_Required__c", "Approval Required", "Checkbox", default=False)
f("Return_Request__c", "Replacement_Product__c", "Replacement Product", "Lookup", ref="Product__c", rel="Replacement_Requests", rellabel="Exchange Requests (Replacement)")
f("Return_Request__c", "Price_Difference__c", "Price Difference", "Currency", "Replacement price minus price paid (exchanges).")
f("Return_Request__c", "Days_Since_Delivery__c", "Days Since Delivery", "Number", precision=18, scale=0)
f("Return_Request__c", "Approval_Routing_Error__c", "Approval Routing Error", "LongTextArea", "Populated if automatic approval submission failed.", length=2000, lines=3)
f("Return_Request__c", "Product_Name__c", "Product Name", "FormulaText", formula="Order_Item__r.Product_Name__c")

# Case (standard)
f("Case", "Escalation_Reason__c", "Escalation Reason", "Text", "Why the agent escalated.", length=255)
f("Case", "Issue_Type__c", "Issue Type", "Text", length=100)
f("Case", "Related_Order_Number__c", "Related Order Number", "Text", length=20)
f("Case", "Agent_Confidence__c", "Agent Confidence", "Picklist", picklist=pick(["High", "Medium", "Low"], restricted=False))
f("Case", "Approval_Required__c", "Approval Required", "Checkbox", default=False)
f("Case", "Agent_Recommendation__c", "Agent Recommendation", "LongTextArea", length=5000, lines=4)
f("Case", "Related_Return_Request__c", "Related Return Request", "Lookup", ref="Return_Request__c", rel="Cases", rellabel="Cases")
f("Case", "Escalated_By_Agent__c", "Escalated By Agent", "Checkbox", default=False)

# Contact (customers)
f("Contact", "StoreOps_Customer_Id__c", "StoreOps Customer Id", "Text", "External ID for synthetic customer data.", length=20, externalId=True, unique=True)


def field_xml(api, label, typ, desc, o):
    d = {"fullName": api}
    if desc:
        d["description"] = desc
    d["label"] = label
    extra = ""
    if typ == "Text":
        d.update(type="Text", length=o["length"], required=False)
        if o.get("externalId"):
            d.update(externalId=True, unique=True, caseSensitive=False)
    elif typ == "Email":
        d.update(type="Email", required=False, unique=False)
    elif typ == "Date":
        d.update(type="Date", required=False)
    elif typ == "Currency":
        d.update(type="Currency", precision=18, scale=2, required=False)
    elif typ == "Number":
        d.update(type="Number", precision=o["precision"], scale=o["scale"], required=False, unique=False)
    elif typ == "Checkbox":
        d.update(type="Checkbox", defaultValue=o.get("default", False))
    elif typ == "LongTextArea":
        d.update(type="LongTextArea", length=o["length"], visibleLines=o["lines"])
    elif typ == "Lookup":
        d.update(type="Lookup", referenceTo=o["ref"], relationshipName=o["rel"], relationshipLabel=o["rellabel"],
                 deleteConstraint="SetNull", required=False)
    elif typ == "FormulaText":
        d.update(type="Text", formula=o["formula"], formulaTreatBlanksAs="BlankAsBlank", unique=False)
    elif typ == "FormulaNumber":
        d.update(type="Number", formula=o["formula"], formulaTreatBlanksAs="BlankAsZero", precision=o["precision"], scale=o["scale"], unique=False)
    elif typ == "FormulaCurrency":
        d.update(type="Currency", formula=o["formula"], formulaTreatBlanksAs="BlankAsZero", precision=18, scale=2)
    elif typ == "FormulaCheckbox":
        d.update(type="Checkbox", formula=o["formula"], formulaTreatBlanksAs="BlankAsZero")
    elif typ == "Picklist":
        d.update(type="Picklist", required=False)
        p = o["picklist"]
        vals = "".join(
            f"            <value>\n                <fullName>{escape(v)}</fullName>\n                <default>{'true' if v == p['default'] else 'false'}</default>\n                <label>{escape(v)}</label>\n            </value>\n"
            for v in p["values"])
        extra = (f"    <valueSet>\n        <restricted>{'true' if p['restricted'] else 'false'}</restricted>\n"
                 f"        <valueSetDefinition>\n            <sorted>false</sorted>\n{vals}        </valueSetDefinition>\n    </valueSet>\n")
    else:
        raise ValueError(typ)
    if typ not in ("LongTextArea", "Checkbox", "FormulaCheckbox") and not typ.startswith("Formula"):
        d.setdefault("trackTrending", False)
    keys = ["fullName"] + sorted(k for k in d if k != "fullName")
    body = "".join(tag(k, d[k]) for k in keys)
    # valueSet sorts after type
    return f"{HDR}<CustomField {NS}>\n{body}{extra}</CustomField>\n"


def is_formula(typ):
    return typ.startswith("Formula")


for (obj, api, label, typ, desc, o) in F:
    w(f"{MAIN}/objects/{obj}/fields/{api}.field-meta.xml", field_xml(api, label, typ, desc, o))

for obj, m in OBJECTS.items():
    nm = m["name"]
    if nm[1] == "AutoNumber":
        namefield = f"    <nameField>\n        <displayFormat>{nm[2]}</displayFormat>\n        <label>{nm[0]}</label>\n        <trackHistory>false</trackHistory>\n        <type>AutoNumber</type>\n    </nameField>\n"
    else:
        namefield = f"    <nameField>\n        <label>{nm[0]}</label>\n        <trackHistory>false</trackHistory>\n        <type>Text</type>\n    </nameField>\n"
    xml = (f"{HDR}<CustomObject {NS}>\n"
           "    <deploymentStatus>Deployed</deploymentStatus>\n"
           f"    <description>{escape(m['desc'])}</description>\n"
           "    <enableActivities>false</enableActivities>\n"
           "    <enableBulkApi>true</enableBulkApi>\n"
           "    <enableFeeds>false</enableFeeds>\n"
           "    <enableHistory>false</enableHistory>\n"
           "    <enableReports>true</enableReports>\n"
           "    <enableSearch>true</enableSearch>\n"
           "    <enableSharing>true</enableSharing>\n"
           "    <enableStreamingApi>true</enableStreamingApi>\n"
           f"    <label>{m['label']}</label>\n{namefield}"
           f"    <pluralLabel>{m['plural']}</pluralLabel>\n"
           "    <sharingModel>ReadWrite</sharingModel>\n"
           "    <visibility>Public</visibility>\n"
           "</CustomObject>\n")
    w(f"{MAIN}/objects/{obj}/{obj}.object-meta.xml", xml)

    fields = [x for x in F if x[0] == obj]
    # list view
    cols = "".join(f"    <columns>{c}</columns>\n" for c in (["NAME"] + [x[1] for x in fields][:7]))
    w(f"{MAIN}/objects/{obj}/listViews/All.listView-meta.xml",
      f"{HDR}<ListView {NS}>\n    <fullName>All</fullName>\n{cols}    <filterScope>Everything</filterScope>\n    <label>All</label>\n</ListView>\n")

    # layout
    items = [("Name", "Readonly" if nm[1] == "AutoNumber" else "Required")] + [
        (x[1], "Readonly" if is_formula(x[3]) else "Edit") for x in fields]
    half = (len(items) + 1) // 2
    def col(its):
        return "        <layoutColumns>\n" + "".join(
            f"            <layoutItems>\n                <behavior>{b}</behavior>\n                <field>{fl}</field>\n            </layoutItems>\n" for fl, b in its) + "        </layoutColumns>\n"
    sysinfo = ("    <layoutSections>\n        <customLabel>false</customLabel>\n        <detailHeading>true</detailHeading>\n        <editHeading>false</editHeading>\n        <label>System Information</label>\n"
               + col([("CreatedById", "Readonly")]) + col([("LastModifiedById", "Readonly")]) +
               "        <style>TwoColumnsTopToBottom</style>\n    </layoutSections>\n")
    related = {
        "Product__c": ["Inventory__c.Product__c", "Order_Item__c.Product__c"],
        "Customer_Order__c": ["Order_Item__c.Order__c"],
        "Order_Item__c": ["Return_Request__c.Order_Item__c"],
        "Return_Request__c": ["Case.Related_Return_Request__c"],
        "Inventory__c": [],
    }[obj]
    rl = "".join(f"    <relatedLists>\n        <fields>NAME</fields>\n        <relatedList>{r}</relatedList>\n    </relatedLists>\n" for r in related)
    if obj == "Return_Request__c":
        rl += "    <relatedLists>\n        <relatedList>RelatedProcessHistoryList</relatedList>\n    </relatedLists>\n"
    layout = (f"{HDR}<Layout {NS}>\n    <layoutSections>\n        <customLabel>false</customLabel>\n        <detailHeading>false</detailHeading>\n        <editHeading>true</editHeading>\n        <label>Information</label>\n"
              + col(items[:half]) + col(items[half:]) + "        <style>TwoColumnsTopToBottom</style>\n    </layoutSections>\n" + sysinfo + rl +
              "    <showEmailCheckbox>false</showEmailCheckbox>\n    <showHighlightsPanel>false</showHighlightsPanel>\n    <showInteractionLogPanel>false</showInteractionLogPanel>\n    <showRunAssignmentRulesCheckbox>false</showRunAssignmentRulesCheckbox>\n    <showSubmitAndAttachButton>false</showSubmitAndAttachButton>\n</Layout>\n")
    w(f"{MAIN}/layouts/{obj}-{m['label']} Layout.layout-meta.xml", layout)

    # tab
    w(f"{MAIN}/tabs/{obj}.tab-meta.xml",
      f"{HDR}<CustomTab {NS}>\n    <customObject>true</customObject>\n    <motif>{m['motif']}</motif>\n</CustomTab>\n")

# ---------------------------------------------------------------- app
tabs = ["standard-home", "Customer_Order__c", "Order_Item__c", "Return_Request__c", "Product__c", "Inventory__c", "standard-Case", "standard-Contact", "standard-report"]
w(f"{MAIN}/applications/StoreOps.app-meta.xml",
  f"{HDR}<CustomApplication {NS}>\n    <brand>\n        <headerColor>#0B5CAB</headerColor>\n        <shouldOverrideOrgTheme>false</shouldOverrideOrgTheme>\n    </brand>\n"
  "    <description>StoreOps Retail operations console: orders, inventory, return requests and agent escalations.</description>\n"
  "    <formFactors>Small</formFactors>\n    <formFactors>Large</formFactors>\n    <isNavAutoTempSaveDisabled>false</isNavAutoTempSaveDisabled>\n    <isNavPersonalizationDisabled>false</isNavPersonalizationDisabled>\n"
  "    <label>StoreOps</label>\n    <navType>Standard</navType>\n" + "".join(f"    <tabs>{t}</tabs>\n" for t in tabs) +
  "    <uiType>Lightning</uiType>\n</CustomApplication>\n")

# ---------------------------------------------------------------- permission sets
def perm_set(name, label, desc, objects_crud, field_rw, extra="", app=False, tabs_vis=False):
    parts = []
    if app:
        parts.append("    <applicationVisibilities>\n        <application>StoreOps</application>\n        <visible>true</visible>\n    </applicationVisibilities>\n")
    parts.append(f"    <description>{escape(desc)}</description>\n")
    for (obj, api, typ) in field_rw:
        editable = "false" if is_formula(typ) else "true"
        parts.append(f"    <fieldPermissions>\n        <editable>{editable}</editable>\n        <field>{obj}.{api}</field>\n        <readable>true</readable>\n    </fieldPermissions>\n")
    parts.append(extra.get("flows", "") if isinstance(extra, dict) else "")
    parts.append("    <hasActivationRequired>false</hasActivationRequired>\n")
    parts.append(f"    <label>{label}</label>\n")
    for obj, (c, r, e, d, va, ma) in objects_crud:
        parts.append(f"    <objectPermissions>\n        <allowCreate>{str(c).lower()}</allowCreate>\n        <allowDelete>{str(d).lower()}</allowDelete>\n        <allowEdit>{str(e).lower()}</allowEdit>\n        <allowRead>{str(r).lower()}</allowRead>\n        <modifyAllRecords>{str(ma).lower()}</modifyAllRecords>\n        <object>{obj}</object>\n        <viewAllRecords>{str(va).lower()}</viewAllRecords>\n    </objectPermissions>\n")
    if tabs_vis:
        for obj in OBJECTS:
            parts.append(f"    <tabSettings>\n        <tab>{obj}</tab>\n        <visibility>Visible</visibility>\n    </tabSettings>\n")
    return f"{HDR}<PermissionSet {NS}>\n" + "".join(parts) + "</PermissionSet>\n"

all_fields = sorted([(o, a, t) for (o, a, l, t, d, x) in F], key=lambda x: (x[0], x[1]))
crud = [(o, (True, True, True, True, True, True)) for o in sorted(OBJECTS)]
crud = [("Case", (True, True, True, False, False, False)), ("Contact", (False, True, False, False, False, False))] + crud
crud.sort(key=lambda x: x[0])
w(f"{MAIN}/permissionsets/StoreOps_Operations.permissionset-meta.xml",
  perm_set("StoreOps_Operations", "StoreOps Operations",
           "For StoreOps employees: full access to products, inventory, orders, return requests and escalation fields.",
           crud, all_fields, app=True, tabs_vis=True))

FLOWS = ["Check_Inventory", "Escalate_To_Case", "Get_Order_Details", "Get_Return_Status", "Process_Return_Exchange"]
flows_xml = "".join(f"    <flowAccesses>\n        <enabled>true</enabled>\n        <flow>{fl}</flow>\n    </flowAccesses>\n" for fl in FLOWS)
w(f"{MAIN}/permissionsets/StoreOps_Agent_Access.permissionset-meta.xml",
  perm_set("StoreOps_Agent_Access", "StoreOps Agent Access",
           "Assign to the Agentforce agent user. Grants access ONLY to the five StoreOps flows; the agent has no direct object access, so all data access goes through flows that enforce identity verification and policy.",
           [], [], extra={"flows": flows_xml}))

print(f"objects: {len(OBJECTS)}, fields: {len(F)}")
