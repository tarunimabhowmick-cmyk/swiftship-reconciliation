import csv, sqlite3
from datetime import datetime, timedelta
from ingest import ROOT, load

AS_OF = datetime(2026, 12, 30)
PENALTY_PCT = {"Enterprise": 10, "Standard": 5}

def reconcile(db_path=ROOT / "swiftship.db"):
    load(db_path)
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    with open(ROOT / "data/rate_card.csv", newline="") as f:
        rates = {r["carrier_code"]: round(float(r["rate_usd"]) * 100) for r in csv.DictReader(f)}

    orders = {r["order_id"]: r for r in db.execute("SELECT * FROM orders")}
    events, invoices = {}, {}
    for e in db.execute("SELECT * FROM events ORDER BY event_time, event_id"):
        events.setdefault(e["order_id"], []).append(e)
    for i in db.execute("SELECT * FROM invoices ORDER BY invoice_id"):
        invoices.setdefault(i["order_id"], []).append(i)

    found = []

    def add(kind, fix, order_id, cents, reason, invoice_id=""):
        order = orders.get(order_id)
        carrier = order["carrier_code"] if order else ""
        if not carrier and order_id in invoices:
            carrier = invoices[order_id][0]["carrier_code"]
        tier = order["customer_tier"] if order else "Unknown"
        found.append((kind, fix, order_id, invoice_id, carrier or "Unknown", tier, cents, reason))

    for oid, o in orders.items():
        history = events.get(oid, [])
        cancelled = o["order_status"] == "Cancelled"
        delivered = next((e["event_time"] for e in history if e["status"] == "Delivered"), None)
        penalty = (o["value_cents"] * PENALTY_PCT[o["customer_tier"]] + 50) // 100
        deadline = o["promised_date"] + "T23:59:59"

        # SLA breach
        breached = not cancelled and (delivered or AS_OF.isoformat()) > deadline
        if breached:
            state = f"delivered {delivered}" if delivered else "still not delivered"
            add("SLA breach", "Act on late shipments", oid, penalty,
                f"Promised {o['promised_date']}, {state}")

        # Stalled
        if history and not delivered and not cancelled:
            last = history[-1]["event_time"]
            if AS_OF - datetime.fromisoformat(last) > timedelta(hours=48):
                add("Stalled shipment", "Chase stalled shipments", oid,
                    0 if breached else penalty, f"No update since {last}")

        # Contradictory status
        if delivered and any(e["event_time"] > delivered and e["status"] != "Delivered" for e in history):
            add("Orphan or conflict", "Fix conflicting statuses", oid, 0,
                f"Tracking continues after delivery on {delivered}")
        if cancelled and history:
            add("Orphan or conflict", "Fix conflicting statuses", oid, 0,
                "Cancelled order has tracking updates")

        # Billing overcharge
        charges = [i for i in invoices.get(oid, []) if i["type"] == "carrier_charge"]
        for number, inv in enumerate(charges):
            amount, rate = inv["amount_cents"], rates.get(inv["carrier_code"])
            if cancelled:
                add("Billing overcharge", "Stop bills for cancelled shipments", oid, amount,
                    "Billed for a cancelled order", inv["invoice_id"])
            elif number > 0:
                add("Billing overcharge", "Block duplicate invoices", oid, amount,
                    f"Already billed on {charges[0]['invoice_id']}", inv["invoice_id"])
            elif rate and amount * 100 > rate * 102:
                add("Billing overcharge", "Check bills against the rate card", oid, amount - rate,
                    f"Invoiced ${amount / 100:.2f}, contracted ${rate / 100:.2f}", inv["invoice_id"])

    # Orphans
    for oid, rows in invoices.items():
        if oid not in orders:
            for inv in rows:
                add("Orphan or conflict", "Reject bills with no order", oid, inv["amount_cents"],
                    "Invoice has no ERP order", inv["invoice_id"])
    for oid in events:
        if oid not in orders:
            add("Orphan or conflict", "Trace unknown tracking", oid, 0, "Tracking has no ERP order")

    db.executescript("""DROP TABLE IF EXISTS exceptions;
        CREATE TABLE exceptions (type TEXT, fix TEXT, order_id TEXT, invoice_id TEXT,
        carrier TEXT, tier TEXT, amount_cents INTEGER, reason TEXT);""")
    db.executemany("INSERT INTO exceptions VALUES (?,?,?,?,?,?,?,?)", found)
    db.commit()
    db.close()

def report(db_path=ROOT / "swiftship.db"):
    db = sqlite3.connect(db_path)
    total = db.execute("SELECT SUM(amount_cents) FROM exceptions").fetchone()[0]
    print(f"TOTAL AT RISK: ${total / 100:,.2f}")
    savings = db.execute("""SELECT SUM(amount_cents) FROM exceptions
        WHERE type IN ('Stalled shipment', 'Billing overcharge')""").fetchone()[0]
    print(f"POSSIBLE SAVINGS (up to): ${savings / 100:,.2f}")
    for column, title, limit in [("type", "BY TYPE", 10), ("carrier", "BY CARRIER", 10), ("fix", "TOP 3 FIXES", 3)]:
        print(f"\n{title}")
        query = f"""SELECT {column}, COUNT(*), SUM(amount_cents) FROM exceptions
                    GROUP BY {column} ORDER BY 3 DESC LIMIT {limit}"""
        for name, count, cents in db.execute(query):
            print(f"  {name:<36}{count:>4}  ${cents / 100:>10,.2f}")
    db.close()

if __name__ == "__main__":
    reconcile()
    report()