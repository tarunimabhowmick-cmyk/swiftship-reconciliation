import csv, json, random
from datetime import datetime, timedelta

random.seed(42)  # same data on every run
RATES = {"BLD": 120, "DHL": 180, "FDX": 160, "DLV": 90}

def when(month_day):
    """Day 1 = 1 Dec 2026; day 32 = 1 Jan 2027."""
    return datetime(2026, 12, 1) + timedelta(days=month_day - 1, hours=random.randint(6, 18))

def messy_date(d):
    return d.strftime(random.choice(["%Y-%m-%d", "%d/%m/%Y", "%d %b %Y"]))

def messy_time(d):
    return random.choice([d.strftime("%Y-%m-%dT%H:%M:%SZ"), d.strftime("%d/%m/%Y %H:%M")])

kinds = (["ontime"] * 30 + ["late"] * 10 + ["stalled"] * 5 + ["overdue"] * 5 +
         ["transit"] * 4 + ["cancelled"] * 3 + ["conflict"] * 3)
random.shuffle(kinds)

orders, events, invoices = [], [], []

def add_event(order_id, status, time):
    events.append({"event_id": f"EVT-{len(events) + 1:04}", "order_id": order_id,
                   "status": status, "timestamp": messy_time(time)})

def add_invoice(order_id, carrier, usd, kind="carrier_charge"):
    currency = random.choice(["USD", "USD", "INR", "EUR"])
    amount = usd * {"USD": 1, "INR": 85, "EUR": 1 / 1.10}[currency]
    invoices.append({"invoice_id": f"INV-{len(invoices) + 1:04}", "order_id": order_id,
                     "carrier_code": carrier, "type": kind,
                     "amount": f"{amount:.2f}", "currency": currency,
                     "invoice_date": messy_date(when(28))})

for i, kind in enumerate(kinds, start=1):
    oid = f"ORD-{1000 + i}"
    carrier = random.choice(list(RATES))
    day = {"stalled": 24, "overdue": 15, "transit": 27}.get(kind, random.randint(1, 18))
    promised = day + (8 if kind == "stalled" else 5 if kind != "transit" else 6)
    currency = random.choice(["USD", "USD", "INR"])
    value = random.randint(800, 6000) * (85 if currency == "INR" else 1)
    orders.append({"order_id": oid, "order_date": messy_date(when(day)),
                   "promised_date": messy_date(when(promised)),
                   "order_value": value, "currency": currency,
                   "customer_tier": random.choice(["Enterprise", "Standard"]),
                   "carrier_code": carrier,
                   "order_status": "Cancelled" if kind == "cancelled" else "Active"})

    if kind != "cancelled":
        add_event(oid, "PickedUp", when(day + 1))
        add_event(oid, "InTransit", when(day + 2))
    if kind in ("ontime", "late", "conflict"):
        done = day + (7 if kind == "late" else 4)
        add_event(oid, "OutForDelivery", when(done) - timedelta(hours=6))
        add_event(oid, "Delivered", when(done))
    if kind == "conflict":
        add_event(oid, "InTransit", when(day + 6))  # moving again after delivery
    if kind == "overdue":
        add_event(oid, "Delayed", when(29))

    add_invoice(oid, carrier, RATES[carrier] * random.choice([1, 1, 1.01]))

# Fault: missing carrier codes
for o in random.sample(orders, 4):
    o["carrier_code"] = ""

# Fault: overcharges, and the same charge billed again under a new invoice ID
billable = [n for n, k in enumerate(kinds) if k != "cancelled"]
picked = random.sample(billable, 15)
for n in picked[:10]:
    inv = invoices[n]
    inv["amount"] = f"{float(inv['amount']) * 1.3:.2f}"
for n in picked[10:]:
    invoices.append({**invoices[n], "invoice_id": f"INV-{len(invoices) + 1:04}"})

# Fault: orphans (no such order)
for i in range(1, 4):
    add_invoice(f"ORD-77{i:02}", "DHL", 180)
for i in range(1, 7):
    add_event(f"ORD-88{i:02}", "InTransit", when(20))

# Customer refund claims for some late orders
for n in [n for n, k in enumerate(kinds) if k == "late"][:4]:
    add_invoice(orders[n]["order_id"], orders[n]["carrier_code"], 50, "refund_claim")

# Fault: exact duplicates (same IDs)
orders += random.sample(orders, 4)
events += random.sample(events, 10)
invoices += random.sample(invoices, 3)

# Fault: unreadable records
orders.append({**orders[0], "order_id": "ORD-9001", "promised_date": "31/02/2026"})
orders.append({**orders[1], "order_id": ""})
events.append({"event_id": "EVT-9001", "order_id": "ORD-1001", "status": "InTransit", "timestamp": "not-a-date"})
events.append({"event_id": "EVT-9002", "order_id": "", "status": "Delivered", "timestamp": "2026-12-20T10:00:00Z"})
invoices.append({**invoices[0], "invoice_id": "INV-9001", "amount": "N/A"})
invoices.append({**invoices[1], "invoice_id": "INV-9002", "currency": "XYZ"})

# Fault: events arrive out of order
random.shuffle(events)

with open("data/orders.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=orders[0].keys())
    writer.writeheader()
    writer.writerows(orders)
with open("data/tracking.json", "w") as f:
    json.dump(events, f, indent=2)
with open("data/invoices.json", "w") as f:
    json.dump(invoices, f, indent=2)

print(len(orders), "order rows,", len(events), "events,", len(invoices), "invoices")