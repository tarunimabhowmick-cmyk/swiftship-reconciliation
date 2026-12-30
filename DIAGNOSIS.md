# Root causes: the largest case behind each of the top 3 fixes

## ORD-1057: SLA breach ($404.20 at risk)

**What happened:** Promised 2026-12-20, still not delivered. Promised date: 2026-12-20.

**Tracking:**
- 16 Dec 2026 15:00 UTC: PickedUp
- 17 Dec 2026 10:00 UTC: InTransit
- 29 Dec 2026 15:00 UTC: Delayed

**Billing:**
- INV-0057: invoiced $160.00, contracted $160.00 (FedEx)

**Root cause:** The carrier reported a delay. Likely cause: the warning was not acted on.

## ORD-1038: Stalled shipment ($518.90 at risk)

**What happened:** No update since 2026-12-26T10:00:00. Promised date: 2027-01-01.

**Tracking:**
- 25 Dec 2026 17:00 UTC: PickedUp
- 26 Dec 2026 10:00 UTC: InTransit

**Billing:**
- INV-0038: invoiced $180.00, contracted $180.00 (DHL)

**Root cause:** No tracking update for 86 hours. Likely cause: nobody is alerted when a carrier goes silent.

## ORD-1009: Billing overcharge ($181.80 at risk)

**What happened:** Already billed on INV-0009. Promised date: 2026-12-13.

**Tracking:**
- 09 Dec 2026 06:00 UTC: PickedUp
- 10 Dec 2026 07:00 UTC: InTransit
- 15 Dec 2026 04:00 UTC: OutForDelivery
- 15 Dec 2026 09:00 UTC: Delivered

**Billing:**
- INV-0009: invoiced $181.80, contracted $180.00 (DHL)
- INV-0063: invoiced $181.80, contracted $180.00 (DHL)

**Root cause:** The same shipment was billed again under a new invoice ID. Likely cause: no check for an existing bill before approval.
