# SwiftShip Reconciliation

## Assumptions
- Contracted rates (data/rate_card.csv) are made up: a flat USD price per shipment
- SLA penalty: 10% of order value (Enterprise), 5% (Standard)
- Promised date means by 23:59 UTC on that day
- Overcharge: invoice more than 2% above the rate card; the excess counts
- Cancelled or duplicate bill: the full amount counts
- Stalled: in transit with no update for over 48 hours; penalty at risk, unless already counted as an SLA breach
- Orphan invoice: full amount counts; orphan tracking counts as $0
- Currency: 1 USD = 85 INR, 1 EUR = 1.10 USD (fixed for this exercise)
- Dates written like 03/12/2026 are read as day/month/year
- As-of time: 2026-12-30 00:00 UTC
## Live dashboard
https://swiftship-reconciliation-tarunima.streamlit.app

If the app is asleep, click "Yes, get this app back up!" and wait a minute.

## Documents
- CUSTOMER_HANDOVER.md
- DIAGNOSIS.md
- EMAILS.md

## Run locally
    pip install -r requirements.txt
    python src/seed.py
    streamlit run app.py

## Not included
Customer refund claims are loaded but not counted in the total at risk.

## Extra features
- Approve Dispute, Mark Resolved and Escalate buttons, saved to an audit log
- Edit and replay for quarantined records
- "Simulate dirty feed" button that adds messy test records

These are demo changes and may reset when the app restarts. The audit log does not record who clicked.