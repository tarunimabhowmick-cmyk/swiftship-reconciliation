# SwiftShip: Customer Handover

Prepared by: Tarunima

For: VP of Operations

Date: 30th December, 2026

## 1. Where the money is going
Total at risk is $6,730.16, and it comes from the sample data.
1. The biggest loss is Late parcels ($2,773.60): The promised date has already passed so the penalty is probably lost. The parcels which are still not delivered, the team should get them there quickly and tell the customer.
2. The second problem is Stalled parcels ($1,654.65): They have stopped updating, but the promised date (1 January) hasn't arrived yet. If the team calls the courier now, they may still arrive on time.
3. The third problem is Duplicate bills ($865.20): If a courier charges twice for the same parcel then SwiftShip should refuse to pay the extra bill, or ask for the money back.

SwiftShip could save up to $3,416.56 in a month. The savings come from $1,654.65 if the team acts in time on stalled parcels, and also from $1,761.91 if wrong bills (including duplicates) are stopped or disputed. This is based on sample data and is not guaranteed.
## 2. Day 1 and the next 30 days

**Works today:**

- The manager can see and filter problems, open a parcel's records and use the two draft emails in EMAILS.md. But the data and courier prices are made up.

**Needed from your IT team in weeks 2 to 4:**

1. Real order records:To know what was promised, and by when.
2. Courier tracking updates:To know where each parcel is.
3. Courier bills:To know what SwiftShip was charged.
4. Agreed price list for each courier:To check whether a bill is too high.

## 3. Runbook

### If a carrier feed goes down

1. An operations team member needs to check the dashboard every morning.
2. If several parcels from one courier show as stalled, the team member should contact the courier within 2 hours and ask why the tracking updates have stopped.
3. While waiting, the team member first checks parcels whose promised date is closest, because they could become late soonest.
4. When updates return, they ask the courier to resend the missed updates and the IT person loads them and checks the stalled list again.

### If quarantined records pile up

1. The team member checks the quarantined records every morning and reads the reason for each.
2. They ask the sender (the courier, or SwiftShip's order system team) for the correct value, and then an IT person loads the file again. Records already loaded won't be duplicated.
3. When someone fixes a record and clicks replay, the app checks the corrected record. If the record is now readable, it's added to the data and is counted on the dashboard. The record disappears from the quarantine list, and the audit log records that it was replayed.

## 4. 30-day goals
1. Late shipment rate: We aim to reduce the late shipment rate from 26.3% to 20%	by contacting couriers before the promised date.
2. Wrong bills: We aim to reduce wrong bills from $1,761.91 to $500	by checking prices before payment.
3. Stalled shipments: We aim to reduce stalled shipments from 5 to 1 by checking the dashboard daily.
4. Unsolved quarantined records: We aim to reduce unsolved quarantined records from 6 to 0 by correcting and reloading them daily.
5. Money credited back: We aim to increase money credited back from $0 to $500 by sending dispute emails and following up.