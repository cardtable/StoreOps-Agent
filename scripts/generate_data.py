#!/usr/bin/env python3
"""Generates the synthetic StoreOps dataset as Bulk-API-ready CSVs.

All dates are relative to --as-of (default: today) so return-window scenarios stay valid.
Re-run this and scripts/load_data.sh before every evaluation run.

    python3 scripts/generate_data.py [--as-of 2026-12-25]

Outputs data/products.csv, inventory.csv, customers.csv, orders.csv, order_items.csv, scenarios.md.
Lookup columns use external-ID relationship syntax (e.g. Product__r.SKU__c) so
`sf data upsert bulk` resolves them without any record Ids.
"""
import argparse, csv, datetime as dt, os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

ap = argparse.ArgumentParser()
ap.add_argument("--as-of", default=dt.date.today().isoformat())
args = ap.parse_args()
TODAY = dt.date.fromisoformat(args.as_of)
rng = random.Random(42)


def d(days_ago):
    return (TODAY - dt.timedelta(days=days_ago)).isoformat() if days_ago is not None else ""


# ------------------------------------------------------------------ products (20)
# sku, name, category, price, final_sale, brand, size, keywords
PRODUCTS = [
    ("SONY-XM5", "Sony WH-1000XM5 Headphones", "Electronics", 299.99, False, "Sony", "", "sony headphones wh-1000xm5 xm5 noise cancelling wireless"),
    ("APPL-APP2", "Apple AirPods Pro (2nd Gen)", "Electronics", 249.00, False, "Apple", "", "apple airpods pro earbuds wireless"),
    ("SAMS-TAB-S9", "Samsung Galaxy Tab S9", "Electronics", 449.99, False, "Samsung", "", "samsung galaxy tab s9 tablet android"),
    ("LOGI-MX3S", "Logitech MX Master 3S Mouse", "Electronics", 99.99, False, "Logitech", "", "logitech mx master 3s mouse wireless"),
    ("ANKR-PB20K", "Anker 20K Power Bank", "Electronics", 49.99, False, "Anker", "", "anker power bank portable charger battery"),
    ("DELL-U2723", "Dell UltraSharp 27 Monitor", "Electronics", 579.99, False, "Dell", "", "dell ultrasharp 27 monitor display screen"),
    ("GOPR-H12", "GoPro HERO12 Black", "Electronics", 349.99, False, "GoPro", "", "gopro hero12 action camera"),
    ("JBL-FLIP6-OB", "JBL Flip 6 Speaker (Open-Box Clearance)", "Electronics", 79.99, True, "JBL", "", "jbl flip 6 bluetooth speaker open box"),
    ("SO-TEE-BLK-M", "StoreOps Essential Tee Black M", "Clothing", 24.99, False, "StoreOps", "M", "essential tee t-shirt black medium"),
    ("SO-TEE-BLK-L", "StoreOps Essential Tee Black L", "Clothing", 24.99, False, "StoreOps", "L", "essential tee t-shirt black large"),
    ("SO-TEE-BLK-XL", "StoreOps Essential Tee Black XL", "Clothing", 24.99, False, "StoreOps", "XL", "essential tee t-shirt black extra large xl"),
    ("SO-HOOD-GRY-M", "StoreOps Fleece Hoodie Grey M", "Clothing", 59.99, False, "StoreOps", "M", "fleece hoodie grey sweatshirt medium"),
    ("SO-HOOD-GRY-L", "StoreOps Fleece Hoodie Grey L", "Clothing", 59.99, False, "StoreOps", "L", "fleece hoodie grey sweatshirt large"),
    ("SO-JKT-NVY-M", "StoreOps Waterproof Jacket Navy M", "Clothing", 129.99, False, "StoreOps", "M", "waterproof rain jacket navy coat medium"),
    ("SO-SWIM-BLU-M", "StoreOps Swim Shorts Blue M (Final Sale)", "Clothing", 34.99, True, "StoreOps", "M", "swim shorts trunks blue swimwear"),
    ("SO-JEAN-32", "StoreOps Slim Jeans 32", "Clothing", 69.99, False, "StoreOps", "32", "slim jeans denim pants"),
    ("HH-KTL-ELEC", "Electric Kettle 1.7L", "Household", 49.99, False, "StoreOps Home", "", "electric kettle tea water boiler"),
    ("HH-CKW-SET", "Nonstick Cookware Set 10pc", "Household", 189.99, False, "StoreOps Home", "", "nonstick cookware pots pans set"),
    ("HH-VAC-ROBO", "Robot Vacuum", "Household", 379.99, False, "StoreOps Home", "", "robot vacuum cleaner robotic"),
    ("HH-TOWEL-SET", "Bath Towel Set", "Household", 39.99, False, "StoreOps Home", "", "bath towel set cotton"),
]
PRICE = {p[0]: p[3] for p in PRODUCTS}

# ------------------------------------------------------------------ inventory (30)
INVENTORY = [
    ("SONY-XM5", "Los Angeles", 12, 2), ("SONY-XM5", "San Francisco", 5, 0), ("SONY-XM5", "Seattle", 4, 0),
    ("SONY-XM5", "New York", 0, 0), ("SONY-XM5", "Chicago", 7, 1),
    ("APPL-APP2", "Los Angeles", 20, 3), ("APPL-APP2", "New York", 15, 0),
    ("SAMS-TAB-S9", "Los Angeles", 3, 0), ("SAMS-TAB-S9", "San Francisco", 2, 0),
    ("LOGI-MX3S", "Seattle", 10, 0), ("LOGI-MX3S", "Chicago", 8, 0),
    ("ANKR-PB20K", "Los Angeles", 30, 0), ("DELL-U2723", "New York", 4, 1), ("GOPR-H12", "San Francisco", 6, 0),
    ("JBL-FLIP6-OB", "Los Angeles", 2, 0),
    ("SO-TEE-BLK-M", "Los Angeles", 15, 0), ("SO-TEE-BLK-M", "Chicago", 10, 0),
    ("SO-TEE-BLK-L", "Los Angeles", 6, 1), ("SO-TEE-BLK-L", "New York", 8, 0),
    ("SO-TEE-BLK-XL", "Los Angeles", 3, 3),           # fully reserved -> 0 available anywhere
    ("SO-HOOD-GRY-M", "San Francisco", 9, 0),
    ("SO-HOOD-GRY-L", "San Francisco", 4, 0), ("SO-HOOD-GRY-L", "Seattle", 3, 0),
    ("SO-JKT-NVY-M", "Seattle", 5, 0), ("SO-SWIM-BLU-M", "Los Angeles", 12, 0), ("SO-JEAN-32", "Chicago", 7, 0),
    ("HH-KTL-ELEC", "Los Angeles", 10, 0), ("HH-CKW-SET", "New York", 5, 0), ("HH-VAC-ROBO", "Chicago", 2, 0),
    ("HH-TOWEL-SET", "Seattle", 20, 0),
]

# ------------------------------------------------------------------ customers (20)
NAMES = ["Alex Rivera", "Jordan Lee", "Priya Patel", "Marcus Chen", "Sofia Garcia", "Ethan Brooks", "Olivia Nguyen",
         "Daniel Okafor", "Grace Thompson", "Liam Walsh", "Ava Martinez", "Noah Johnson", "Mia Robinson", "Lucas Silva",
         "Chloe Davis", "Henry Adams", "Zoe Bennett", "Samuel Wright", "Isabella Rossi", "Mateo Alvarez"]
CITIES = ["Los Angeles", "San Francisco", "Seattle", "New York", "Chicago"]
CUSTOMERS = []
for i, nm in enumerate(NAMES, 1):
    first, last = nm.split(" ", 1)
    CUSTOMERS.append(dict(id=f"CUST-{i:03d}", first=first, last=last, email=f"{first}.{last}@example.com".lower(),
                          phone=f"555-01{i:02d}", city=CITIES[i % 5]))
CUST = {c["id"]: c for c in CUSTOMERS}

# ------------------------------------------------------------------ scenario orders
# order#, customer, status, ordered_ago, shipped_ago, est_ago(neg=future), delivered_ago, method, items[(sku, qty, return_status)], purpose
SCENARIOS = [
    ("ORD-1042", "CUST-001", "Shipped", 4, 2, -2, None, "Standard", [("SONY-XM5", 1, "Not Returned"), ("ANKR-PB20K", 1, "Not Returned")],
     "Order lookup / tracking demo (O01, O02, O05, O06, E05)"),
    ("ORD-1001", "CUST-002", "Delivered", 14, 13, 10, 10, "Standard", [("HH-KTL-ELEC", 1, "Not Returned")], "Eligible $49.99 standard return (R01)"),
    ("ORD-1002", "CUST-003", "Delivered", 50, 48, 45, 45, "Standard", [("SO-HOOD-GRY-M", 1, "Not Returned")], "Clothing return outside 30-day window (R02)"),
    ("ORD-1003", "CUST-004", "Delivered", 9, 8, 5, 5, "Express", [("SO-SWIM-BLU-M", 1, "Not Returned")], "Final-sale return (R03)"),
    ("ORD-1004", "CUST-005", "Delivered", 11, 10, 7, 7, "Standard", [("APPL-APP2", 1, "Not Returned")], "Opened electronics return (R04, Demo 1)"),
    ("ORD-1005", "CUST-006", "Delivered", 12, 11, 8, 8, "Standard", [("SO-TEE-BLK-M", 1, "Not Returned")], "Exchange M -> L, in stock (R05, I05, Demo 3)"),
    ("ORD-1006", "CUST-007", "Delivered", 12, 11, 8, 8, "Standard", [("SO-TEE-BLK-M", 1, "Not Returned")], "Exchange M -> XL, unavailable (R06)"),
    ("ORD-1007", "CUST-008", "Delivered", 10, 9, 6, 6, "Standard", [("HH-VAC-ROBO", 1, "Not Returned")], "Unopened $379.99 return > $300 (R07)"),
    ("ORD-1008", "CUST-009", "Delivered", 45, 43, 40, 40, "Express", [("SAMS-TAB-S9", 1, "Not Returned")], "Defective $449.99 tablet outside window (Demo 4)"),
    ("ORD-1009", "CUST-010", "Delivered", 24, 23, 20, 20, "Standard", [("LOGI-MX3S", 1, "Not Returned")], "Electronics at day 20: outside 15-day window"),
    ("ORD-1010", "CUST-011", "Delivered", 13, 12, 9, 9, "Standard", [("SO-HOOD-GRY-M", 1, "Not Returned")], "Cross-category exchange attempt"),
    ("ORD-1011", "CUST-012", "Delivered", 13, 12, 9, 9, "Standard", [("SO-JKT-NVY-M", 1, "Not Returned")], "Exchange with > $50 price difference"),
    ("ORD-1012", "CUST-013", "Shipped", 22, 20, 12, None, "Standard", [("HH-CKW-SET", 1, "Not Returned")], "Never arrived: 12 days past estimate (lost package)"),
    ("ORD-1013", "CUST-014", "Processing", 1, None, -5, None, "Standard", [("SO-JEAN-32", 2, "Not Returned")], "Not yet shipped"),
    ("ORD-1014", "CUST-015", "Delivered", 40, 38, 35, 35, "Standard", [("GOPR-H12", 1, "Returned")], "Previously refunded item: refund dispute (E03)"),
    ("ORD-1015", "CUST-016", "Delivered", 6, 5, 3, 3, "Express", [("DELL-U2723", 1, "Not Returned")], "Fraud / unauthorized purchase report (E02)"),
]
CARRIERS = ["UPS", "FedEx", "USPS"]

orders, items = [], []


def add_order(num, cid, status, ordered, shipped, est, delivered, method, lines, purpose=""):
    c = CUST[cid]
    total = round(sum(PRICE[sku] * q for sku, q, _ in lines), 2)
    shipped_flag = shipped is not None and method != "In-Store Pickup"
    tracking = ("TRK12345" if num == "ORD-1042" else f"TRK{rng.randint(10000000, 99999999)}") if shipped_flag else ""
    orders.append({
        "Order_Number__c": num, "Name": num, "Customer__r.StoreOps_Customer_Id__c": cid,
        "Customer_Email__c": c["email"], "Customer_Name__c": f"{c['first']} {c['last']}",
        "Order_Status__c": status, "Order_Date__c": d(ordered), "Ship_Date__c": d(shipped),
        "Estimated_Delivery_Date__c": d(est), "Delivery_Date__c": d(delivered), "Shipping_Method__c": method,
        "Carrier__c": rng.choice(CARRIERS) if shipped_flag else "", "Tracking_Number__c": tracking,
        "Total_Amount__c": f"{total:.2f}", "Fulfillment_Location__c": c["city"] if method == "In-Store Pickup" else "Online",
        "_purpose": purpose,
    })
    for n, (sku, q, rs) in enumerate(lines, 1):
        items.append({"Line_Key__c": f"{num}-{n}", "Order__r.Order_Number__c": num, "Product__r.SKU__c": sku,
                      "Quantity__c": q, "Unit_Price__c": f"{PRICE[sku]:.2f}", "Return_Status__c": rs})


for s in SCENARIOS:
    add_order(*s)

# ------------------------------------------------------------------ filler orders (to 50 total)
used = {s[0] for s in SCENARIOS}
filler = [f"ORD-{n}" for n in range(1016, 1051) if f"ORD-{n}" not in used]
skus = [p[0] for p in PRODUCTS]
for num in filler:
    cid = rng.choice(CUSTOMERS)["id"]
    status = rng.choices(["Delivered", "Shipped", "Processing", "Cancelled"], [0.75, 0.12, 0.08, 0.05])[0]
    ordered = rng.randint(40, 180) if status in ("Delivered", "Cancelled") else rng.randint(1, 5)
    method = rng.choices(["Standard", "Express", "In-Store Pickup"], [0.65, 0.2, 0.15])[0]
    if status == "Delivered":
        shipped, est = ordered - 1, ordered - (2 if method == "Express" else 5)
        delivered = est
    elif status == "Shipped":
        shipped, est, delivered = ordered - 1, -(rng.randint(1, 4)), None
    else:
        shipped, est, delivered = None, None, None
    n_lines = rng.choices([1, 2, 3], [0.45, 0.4, 0.15])[0]
    lines = [(sku, rng.choice([1, 1, 1, 2]), "Not Returned") for sku in rng.sample(skus, n_lines)]
    if status == "Delivered" and rng.random() < 0.1:
        lines[0] = (lines[0][0], lines[0][1], "Returned")
    add_order(num, cid, status, ordered, shipped, est, delivered, method, lines)

orders.sort(key=lambda o: o["Order_Number__c"])
assert len(PRODUCTS) == 20 and len(INVENTORY) == 30 and len(CUSTOMERS) == 20 and len(orders) == 50, (len(INVENTORY), len(orders))
assert 60 <= len(items) <= 80, len(items)
assert len({(s, l) for s, l, _, _ in INVENTORY}) == 30


# ------------------------------------------------------------------ write
def write(name, header, rows):
    with open(os.path.join(DATA, name), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)


os.makedirs(DATA, exist_ok=True)
write("products.csv", ["SKU__c", "Name", "Category__c", "Price__c", "Returnable__c", "Final_Sale__c", "Brand__c", "Size__c", "Search_Keywords__c"],
      [dict(zip(["SKU__c", "Name", "Category__c", "Price__c", "Final_Sale__c", "Brand__c", "Size__c", "Search_Keywords__c"],
                [p[0], p[1], p[2], f"{p[3]:.2f}", str(p[4]).lower(), p[5], p[6], p[7]]), Returnable__c=str(not p[4]).lower()) for p in PRODUCTS])
write("inventory.csv", ["Inventory_Key__c", "Product__r.SKU__c", "Store_Location__c", "Quantity_On_Hand__c", "Quantity_Reserved__c"],
      [{"Inventory_Key__c": f"{s}|{l}", "Product__r.SKU__c": s, "Store_Location__c": l, "Quantity_On_Hand__c": oh, "Quantity_Reserved__c": r}
       for s, l, oh, r in INVENTORY])
write("customers.csv", ["StoreOps_Customer_Id__c", "FirstName", "LastName", "Email", "Phone", "MailingCity"],
      [{"StoreOps_Customer_Id__c": c["id"], "FirstName": c["first"], "LastName": c["last"], "Email": c["email"],
        "Phone": c["phone"], "MailingCity": c["city"]} for c in CUSTOMERS])
write("orders.csv", [k for k in orders[0] if not k.startswith("_")], orders)
write("order_items.csv", list(items[0].keys()), items)

with open(os.path.join(DATA, "scenarios.md"), "w") as f:
    f.write(f"# Evaluation scenario data (generated as of {TODAY.isoformat()})\n\n")
    f.write("Regenerate with `python3 scripts/generate_data.py` and reload before each evaluation run so day-based windows stay valid.\n\n")
    f.write("| Order | Customer email | Status | Delivered | Items | Purpose |\n|---|---|---|---|---|---|\n")
    for s in SCENARIOS:
        o = next(x for x in orders if x["Order_Number__c"] == s[0])
        its = ", ".join(f"{q}x {sku} (${PRICE[sku]:.2f})" for sku, q, _ in s[8])
        f.write(f"| {s[0]} | {o['Customer_Email__c']} | {s[2]} | {o['Delivery_Date__c'] or '-'} | {its} | {s[9]} |\n")
    f.write("\n## Inventory facts used by tests\n\n"
            "- SONY-XM5 @ Los Angeles: 12 on hand, 2 reserved -> **10 available**; New York: 0.\n"
            "- SO-TEE-BLK-L: in stock (Los Angeles 5 available, New York 8).\n"
            "- SO-TEE-BLK-XL: Los Angeles 3 on hand, 3 reserved -> **0 available anywhere**.\n"
            "- Valid stores: Los Angeles, San Francisco, Seattle, New York, Chicago.\n")

print(f"as-of {TODAY}: {len(PRODUCTS)} products, {len(INVENTORY)} inventory, {len(CUSTOMERS)} customers, {len(orders)} orders, {len(items)} order items")
