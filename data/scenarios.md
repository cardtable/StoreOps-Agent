# Evaluation scenario data (generated as of 2026-12-25)

Regenerate with `python3 scripts/generate_data.py` and reload before each evaluation run so day-based windows stay valid.

| Order | Customer email | Status | Delivered | Items | Purpose |
|---|---|---|---|---|---|
| ORD-1042 | alex.rivera@example.com | Shipped | - | 1x SONY-XM5 ($299.99), 1x ANKR-PB20K ($49.99) | Order lookup / tracking demo (O01, O02, O05, O06, E05) |
| ORD-1001 | jordan.lee@example.com | Delivered | 2026-12-15 | 1x HH-KTL-ELEC ($49.99) | Eligible $49.99 standard return (R01) |
| ORD-1002 | priya.patel@example.com | Delivered | 2026-11-10 | 1x SO-HOOD-GRY-M ($59.99) | Clothing return outside 30-day window (R02) |
| ORD-1003 | marcus.chen@example.com | Delivered | 2026-12-20 | 1x SO-SWIM-BLU-M ($34.99) | Final-sale return (R03) |
| ORD-1004 | sofia.garcia@example.com | Delivered | 2026-12-18 | 1x APPL-APP2 ($249.00) | Opened electronics return (R04, Demo 1) |
| ORD-1005 | ethan.brooks@example.com | Delivered | 2026-12-17 | 1x SO-TEE-BLK-M ($24.99) | Exchange M -> L, in stock (R05, I05, Demo 3) |
| ORD-1006 | olivia.nguyen@example.com | Delivered | 2026-12-17 | 1x SO-TEE-BLK-M ($24.99) | Exchange M -> XL, unavailable (R06) |
| ORD-1007 | daniel.okafor@example.com | Delivered | 2026-12-19 | 1x HH-VAC-ROBO ($379.99) | Unopened $379.99 return > $300 (R07) |
| ORD-1008 | grace.thompson@example.com | Delivered | 2026-11-15 | 1x SAMS-TAB-S9 ($449.99) | Defective $449.99 tablet outside window (Demo 4) |
| ORD-1009 | liam.walsh@example.com | Delivered | 2026-12-05 | 1x LOGI-MX3S ($99.99) | Electronics at day 20: outside 15-day window |
| ORD-1010 | ava.martinez@example.com | Delivered | 2026-12-16 | 1x SO-HOOD-GRY-M ($59.99) | Cross-category exchange attempt |
| ORD-1011 | noah.johnson@example.com | Delivered | 2026-12-16 | 1x SO-JKT-NVY-M ($129.99) | Exchange with > $50 price difference |
| ORD-1012 | mia.robinson@example.com | Shipped | - | 1x HH-CKW-SET ($189.99) | Never arrived: 12 days past estimate (lost package) |
| ORD-1013 | lucas.silva@example.com | Processing | - | 2x SO-JEAN-32 ($69.99) | Not yet shipped |
| ORD-1014 | chloe.davis@example.com | Delivered | 2026-11-20 | 1x GOPR-H12 ($349.99) | Previously refunded item: refund dispute (E03) |
| ORD-1015 | henry.adams@example.com | Delivered | 2026-12-22 | 1x DELL-U2723 ($579.99) | Fraud / unauthorized purchase report (E02) |

## Inventory facts used by tests

- SONY-XM5 @ Los Angeles: 12 on hand, 2 reserved -> **10 available**; New York: 0.
- SO-TEE-BLK-L: in stock (Los Angeles 5 available, New York 8).
- SO-TEE-BLK-XL: Los Angeles 3 on hand, 3 reserved -> **0 available anywhere**.
- Valid stores: Los Angeles, San Francisco, Seattle, New York, Chicago.
