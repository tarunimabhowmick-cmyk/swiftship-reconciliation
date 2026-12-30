import json, sqlite3, uuid
from datetime import datetime
import streamlit as st
from ingest import load_rows, clean_order, clean_event, clean_invoice
from reconcile import reconcile

CLEAN = {"orders": clean_order, "events": clean_event, "invoices": clean_invoice}
ALIASES = {"promise_by": "promised_date"}  # known renamed columns

def connect(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS resolved (hash TEXT PRIMARY KEY)")
    db.execute("CREATE TABLE IF NOT EXISTS audit (time TEXT, record TEXT, action TEXT)")
    return db

def log(db, record, action):
    db.execute("INSERT INTO audit VALUES (?,?,?)",
               (datetime.now().isoformat(timespec="seconds"), record, action))

def rename(row):
    return {ALIASES.get(k, k): v for k, v in row.items()}

def refresh(path):
    reconcile(path)  # reloads the seed files, so hide fixed entries again
    db = connect(path)
    db.execute("DELETE FROM quarantine WHERE hash IN (SELECT hash FROM resolved)")
    db.commit()
    db.close()

def simulate(path):
    tag = uuid.uuid4().hex[:6]
    oid = f"SIM-{tag}"
    order = {"order_id": oid, "order_date": "20/12/2026", "promise_by": "28/12/2026",
             "order_value": "2000", "currency": "USD", "customer_tier": "Enterprise",
             "carrier_code": "DHL", "order_status": "Active"}
    event = {"event_id": f"E-{tag}", "order_id": oid, "status": "PickedUp",
             "timestamp": "2026-12-22T10:00:00Z"}
    invoice = {"invoice_id": f"I-{tag}", "order_id": oid, "carrier_code": "DHL",
               "type": "carrier_charge", "amount": "500", "currency": "USD",
               "invoice_date": "2026-12-23"}
    batch = {
        "orders": [order, {**order, "order_id": f"BAD-{tag}", "promise_by": "31/02/2026"}],
        "events": [event, event, {**event, "event_id": f"B-{tag}", "timestamp": "bad"}],
        "invoices": [invoice,
                     {**invoice, "invoice_id": f"O-{tag}", "order_id": f"NONE-{tag}", "amount": "180"},
                     {**invoice, "invoice_id": f"B-{tag}", "amount": "N/A"}],
    }
    db = connect(path)
    for table, rows in batch.items():
        load_rows(db, table, [rename(r) for r in rows], CLEAN[table])
    log(db, oid, "Simulated dirty feed")
    db.commit()
    db.close()
    refresh(path)

def replay(path, record, text):
    old_hash, source, reason, _ = record
    db = connect(path)
    try:
        row = rename(json.loads(text))
        CLEAN[source](row)  # check it is readable before loading
        if load_rows(db, source, [row], CLEAN[source])["quarantined"]:
            raise ValueError("this ID already exists with different data")
        db.execute("INSERT OR IGNORE INTO resolved VALUES (?)", (old_hash,))
        log(db, reason, "Replayed quarantined record")
        db.commit()
    finally:
        db.close()
    refresh(path)

def actions(path, item):
    record = f"{item.type} | {item.order_id} {item.invoice_id}"
    for column, name in zip(st.columns(3), ["Approve Dispute", "Mark Resolved", "Escalate"]):
        if column.button(name):
            db = connect(path)
            log(db, record, name)
            db.commit()
            db.close()
            st.rerun()

def tools(path):
    with st.sidebar:
        if st.button("Simulate dirty feed"):
            simulate(path)
            st.success("New messy records loaded")

        st.subheader("Fix a quarantined record")
        db = connect(path)
        bad = db.execute("SELECT hash, source, reason, raw FROM quarantine").fetchall()
        db.close()
        if bad:
            pick = st.selectbox("Record", bad, format_func=lambda r: f"{r[1]}: {r[2]}")
            text = st.text_area("Edit, then replay", pick[3], height=220, key=pick[0])
            if st.button("Replay"):
                try:
                    replay(path, pick, text)
                    fixed = True
                except Exception as error:
                    fixed = False
                    st.error(f"Still unreadable: {error}")
                if fixed:
                    st.rerun()

        with st.expander("Audit log"):
            db = connect(path)
            for entry in db.execute("SELECT * FROM audit ORDER BY time DESC"):
                st.text(" | ".join(entry))
            db.close()