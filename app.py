import sqlite3, sys
from pathlib import Path
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from reconcile import reconcile
from stretch import actions, tools

DB = Path(__file__).parent / "swiftship.db"
st.set_page_config(page_title="SwiftShip", layout="wide")

@st.cache_resource
def build():
    reconcile(DB)

build()
tools(DB)
db = sqlite3.connect(DB)

def table(sql, params=()):
    return pd.read_sql_query(sql, db, params=params)

exceptions = table("SELECT * FROM exceptions ORDER BY amount_cents DESC")
orders = table("""SELECT o.order_id, o.customer_tier AS tier, o.order_status,
    COALESCE(NULLIF(o.carrier_code, ''),
      (SELECT carrier_code FROM invoices i WHERE i.order_id = o.order_id LIMIT 1),
      'Unknown') AS carrier
    FROM orders o""")

st.title("SwiftShip: where the money is going")

# Filters (empty means all)
c1, c2, c3 = st.columns(3)
carriers = c1.multiselect("Carrier", sorted(exceptions.carrier.unique()))
tiers = c2.multiselect("Tier", sorted(exceptions.tier.unique()))
types = c3.multiselect("Exception type", sorted(exceptions.type.unique()))

view, scope = exceptions, orders[orders.order_status != "Cancelled"]
if carriers:
    view, scope = view[view.carrier.isin(carriers)], scope[scope.carrier.isin(carriers)]
if tiers:
    view, scope = view[view.tier.isin(tiers)], scope[scope.tier.isin(tiers)]
if types:
    view = view[view.type.isin(types)]
view = view.reset_index(drop=True)

# KPIs
breached = set(exceptions[exceptions.type == "SLA breach"].order_id)
rate = scope.order_id.isin(breached).mean() if len(scope) else 0
over = view[view.type == "Billing overcharge"]
quarantine = table("SELECT source, reason, raw FROM quarantine")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total at risk", f"${view.amount_cents.sum() / 100:,.2f}")
k2.metric("SLA breach rate", f"{rate:.1%}")
k3.metric(f"Overcharges found: {len(over)}", f"${over.amount_cents.sum() / 100:,.2f}")
k4.metric("Quarantined records", len(quarantine))

# Exception list
st.subheader("Exceptions (tick a row to see the records)")
shown = view.assign(amount_usd=view.amount_cents / 100)[
    ["type", "order_id", "invoice_id", "carrier", "tier", "amount_usd", "reason"]]
event = st.dataframe(shown, hide_index=True, width="stretch",
                     on_select="rerun", selection_mode="single-row",
                     column_config={"amount_usd": st.column_config.NumberColumn(format="$%.2f")})

rows = event.selection.rows
if rows and rows[0] < len(view):
    item = view.iloc[rows[0]]
    oid = item.order_id
    st.subheader(f"{item.type}: {oid}")
    st.text(item.reason)
    actions(DB, item)

    erp, tracking, billing = st.columns(3)
    erp.markdown("**ERP order**")
    order = table("SELECT * FROM orders WHERE order_id = ?", (oid,))
    if order.empty:
        erp.warning("No ERP order")
    else:
        record = order.iloc[0].to_dict()
        record["order_value_usd"] = record.pop("value_cents") / 100
        erp.json(record)

    tracking.markdown("**Tracking**")
    tracking.dataframe(table("""SELECT event_time, status, event_id FROM events
        WHERE order_id = ? ORDER BY event_time""", (oid,)), hide_index=True)

    billing.markdown("**Invoices**")
    billing.dataframe(table("""SELECT invoice_id, type, amount_cents / 100.0 AS amount_usd,
        original_amount, currency, invoice_date FROM invoices
        WHERE order_id = ?""", (oid,)), hide_index=True)

with st.expander("Quarantined records"):
    st.dataframe(quarantine, hide_index=True, width="stretch")

st.subheader("Top 3 fixes by dollar value")
top = view.groupby("fix").amount_cents.sum().nlargest(3) / 100
for number, (fix, dollars) in enumerate(top.items(), start=1):
    st.text(f"{number}. {fix}: ${dollars:,.2f}")

db.close()