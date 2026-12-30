import csv, sqlite3
from datetime import datetime
from reconcile import ROOT, AS_OF, reconcile

reconcile()
db = sqlite3.connect(ROOT / "swiftship.db")
db.row_factory = sqlite3.Row
with open(ROOT / "data/rate_card.csv", newline="") as f:
    rates = {r["carrier_code"]: (r["carrier_name"], float(r["rate_usd"])) for r in csv.DictReader(f)}

def q(sql, *params):
    return db.execute(sql, params).fetchall()

def money(cents):
    return f"${cents / 100:,.2f}"

def stamp(text):
    return datetime.fromisoformat(text).strftime("%d %b %Y %H:%M UTC")

fixes = q("""SELECT fix, SUM(amount_cents) AS total FROM exceptions
             GROUP BY fix ORDER BY total DESC LIMIT 3""")

# Root causes: the largest case behind each of the top 3 fixes
doc = ["# Root causes: the largest case behind each of the top 3 fixes"]
for f in fixes:
    x = q("SELECT * FROM exceptions WHERE fix = ? ORDER BY amount_cents DESC, order_id", f["fix"])[0]
    oid = x["order_id"]
    order = q("SELECT * FROM orders WHERE order_id = ?", oid)[0]
    events = q("SELECT * FROM events WHERE order_id = ? ORDER BY event_time", oid)
    doc += [f"\n## {oid}: {x['type']} ({money(x['amount_cents'])} at risk)",
            f"\n**What happened:** {x['reason']}. Promised date: {order['promised_date']}.",
            "\n**Tracking:**"]
    doc += [f"- {stamp(e['event_time'])}: {e['status']}" for e in events]
    doc += ["\n**Billing:**"]
    for i in q("SELECT * FROM invoices WHERE order_id = ? AND type = 'carrier_charge' ORDER BY invoice_id", oid):
        name, rate = rates[i["carrier_code"]]
        doc.append(f"- {i['invoice_id']}: invoiced {money(i['amount_cents'])}, contracted ${rate:,.2f} ({name})")
    if x["type"] == "Billing overcharge":
        cause = "The same shipment was billed again under a new invoice ID. Likely cause: no check for an existing bill before approval."
    elif x["type"] == "Stalled shipment":
        hours = int((AS_OF - datetime.fromisoformat(events[-1]["event_time"])).total_seconds() // 3600)
        cause = f"No tracking update for {hours} hours. Likely cause: nobody is alerted when a carrier goes silent."
    else:
        warned = any(e["status"] == "Delayed" for e in events)
        cause = ("The carrier reported a delay. Likely cause: the warning was not acted on." if warned else
                 "No delay warning appears in tracking. Likely cause: lateness is only noticed after the promised date.")
    doc.append(f"\n**Root cause:** {cause}")

# Email 1: dispute to the carrier with the most overcharges
code = q("""SELECT carrier FROM exceptions WHERE type = 'Billing overcharge'
            GROUP BY carrier ORDER BY SUM(amount_cents) DESC LIMIT 1""")[0]["carrier"]
lines = q("""SELECT * FROM exceptions WHERE type = 'Billing overcharge' AND carrier = ?
             ORDER BY invoice_id""", code)
name = rates[code][0]
disputed = money(sum(l["amount_cents"] for l in lines))
items = "\n".join(f"- {l['invoice_id']}, order {l['order_id']}: {money(l['amount_cents'])} disputed. {l['reason']}."
                  for l in lines)

dispute = f"""## Email 1: Carrier dispute

Subject: Invoice dispute: {disputed} across {len(lines)} invoices

Hello {name} Billing Team,

We are disputing the following charges:

{items}

Total disputed: {disputed}

Please send a credit note for these amounts, or proof that each charge is valid, within 5 business days.

Regards,
Tarunima
SwiftShip Logistics Operations
"""

total = q("SELECT SUM(amount_cents) FROM exceptions")[0][0]
ranked = "\n".join(f"{n}. {f['fix']}: {money(f['total'])}" for n, f in enumerate(fixes, 1))

update = f"""## Email 2: Customer update

Subject: SwiftShip: {money(total)} at risk, and what happens next

Hello,

As of {AS_OF:%d %b %Y}, we found {money(total)} at risk in the records we checked. This is not yet recovered money.

The three most valuable fixes are:

{ranked}

What happens next:
- Today: your operations team chases the stalled and overdue shipments.
- This week: we send carrier disputes, starting with {name} for {disputed}.
- In 30 days: we review how much has been credited or avoided.

Regards,
Tarunima
"""

(ROOT / "DIAGNOSIS.md").write_text("\n".join(doc) + "\n", encoding="utf-8")
(ROOT / "EMAILS.md").write_text(dispute + "\n" + update, encoding="utf-8")
print("Created DIAGNOSIS.md and EMAILS.md")