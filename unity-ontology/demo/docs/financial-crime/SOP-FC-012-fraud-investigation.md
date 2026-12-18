+++
tables = ["financial_crime.fraud.cases", "retail_banking.payments.transfers"]
synonyms = ["fraud investigation", "follow the money"]
updated = 2026-11-02T00:00:00Z
+++

## Customer roles in a fraud case

Every case says what part our customer played, in `customer_role`. `VIC` is a victim: they lost money and did nothing wrong. `SUS` is a suspect: we believe they committed the fraud. `MUL` is a money mule: their account moved stolen money for others.

About nine in ten cases are victims. Never treat a customer as a risk only because they have a fraud case. Check the role first.

## Follow the money: tracing a payment scam

Use these steps when scam cases jump, or when one payment needs tracing.

1. **Find the cases.** Count `PAYMENT_SCAM` cases by month of `loss_date`. Read a few narratives to see how the scam works.
2. **Find where the money went.** Join `evidence_id` to `transfers.transfer_id` and group by `destination_account`. Accounts starting `LFG-` are ours.
3. **See what those accounts did next.** List their outgoing transfers within 24 hours. Compare `device_id`: many accounts on one device means one person is running them.
4. **Follow it to the end.** Repeat for the next account until the money leaves Larkfield. Check the destination country against `financial_crime.aml.country_risk`.
5. **Look back at our own alerts.** Search `financial_crime.aml.alerts` for the same accounts. Alerts closed as false positives may need to be reopened.
6. **Check the other businesses.** See whether the suspects and mules also hold insurance. Use the special investigations referral rule.

Finish with the amount lost, the amount that left the country, the accounts to restrict and the alerts to reopen.

## Confidentiality

Never tell a customer that they are under investigation or that a suspicious activity report exists. Do not share case details outside Financial Crime. Insurance special investigators receive only the claim number and a referral reason.
