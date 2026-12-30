import csv, hashlib, json, sqlite3
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TO_USD = {"USD": Decimal("1"), "INR": Decimal("1") / Decimal("85"), "EUR": Decimal("1.10")}
STATUSES = {"PickedUp", "InTransit", "Delayed", "OutForDelivery", "Delivered"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (order_id TEXT PRIMARY KEY, order_date TEXT,
  promised_date TEXT, value_cents INTEGER, customer_tier TEXT, carrier_code TEXT, order_status TEXT);
CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, order_id TEXT, status TEXT, event_time TEXT);
CREATE TABLE IF NOT EXISTS invoices (invoice_id TEXT PRIMARY KEY, order_id TEXT, carrier_code TEXT,
  type TEXT, amount_cents INTEGER, original_amount TEXT, currency TEXT, invoice_date TEXT);
CREATE TABLE IF NOT EXISTS quarantine (hash TEXT PRIMARY KEY, source TEXT, reason TEXT, raw TEXT);
"""

def need(row, field):
    value = str(row.get(field) or "").strip()
    if not value:
        raise ValueError(f"missing {field}")
    return value

def parse(row, field, formats):
    text = need(row, field)
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    raise ValueError(f"unreadable {field}: {text}")

def date(row, field):
    return parse(row, field, ["%Y-%m-%d", "%d/%m/%Y", "%d %b %Y"]).date().isoformat()

def cents(row, field):
    text, currency = need(row, field), need(row, "currency")
    if currency not in TO_USD:
        raise ValueError(f"unknown currency: {currency}")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"unreadable {field}: {text}")
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"invalid {field}: {text}")
    return int((amount * TO_USD[currency] * 100).quantize(Decimal("1"), ROUND_HALF_UP))

def clean_order(r):
    if need(r, "customer_tier") not in ("Enterprise", "Standard"):
        raise ValueError(f"unknown customer_tier: {r['customer_tier']}")
    return (need(r, "order_id"), date(r, "order_date"), date(r, "promised_date"),
            cents(r, "order_value"), need(r, "customer_tier"),
            (r.get("carrier_code") or "").strip(), need(r, "order_status"))

def clean_event(r):
    status = need(r, "status")
    if status not in STATUSES:
        raise ValueError(f"unknown status: {status}")
    time = parse(r, "timestamp", ["%Y-%m-%dT%H:%M:%SZ", "%d/%m/%Y %H:%M"])
    return (need(r, "event_id"), need(r, "order_id"), status, time.isoformat())

def clean_invoice(r):
    return (need(r, "invoice_id"), need(r, "order_id"), need(r, "carrier_code"),
            need(r, "type"), cents(r, "amount"), need(r, "amount"),
            need(r, "currency"), date(r, "invoice_date"))

def load_rows(db, table, rows, clean):
    stats = {"received": len(rows), "new": 0, "duplicate": 0, "quarantined": 0}
    key = db.execute(f"PRAGMA table_info({table})").fetchone()[1]
    for row in rows:
        try:
            record = clean(row)
            old = db.execute(f"SELECT * FROM {table} WHERE {key} = ?", (record[0],)).fetchone()
            if old is None:
                marks = ",".join("?" * len(record))
                db.execute(f"INSERT INTO {table} VALUES ({marks})", record)
                stats["new"] += 1
            elif tuple(old) == record:
                stats["duplicate"] += 1
            else:
                raise ValueError(f"same {key} already loaded with different data")
        except ValueError as error:
            raw = json.dumps(row, sort_keys=True)
            digest = hashlib.sha256((table + raw).encode()).hexdigest()
            db.execute("INSERT OR IGNORE INTO quarantine VALUES (?,?,?,?)",
                       (digest, table, str(error), raw))
            stats["quarantined"] += 1
    return stats

def load(db_path=ROOT / "swiftship.db"):
    db = sqlite3.connect(db_path)
    db.executescript(SCHEMA)
    with open(ROOT / "data/orders.csv", newline="") as f:
        orders = list(csv.DictReader(f))
    events = json.loads((ROOT / "data/tracking.json").read_text())
    invoices = json.loads((ROOT / "data/invoices.json").read_text())
    results = {
        "orders": load_rows(db, "orders", orders, clean_order),
        "events": load_rows(db, "events", events, clean_event),
        "invoices": load_rows(db, "invoices", invoices, clean_invoice),
    }
    db.commit()
    db.close()
    return results

if __name__ == "__main__":
    for name, stats in load().items():
        print(name, stats)