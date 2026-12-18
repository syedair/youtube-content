+++
tables = ["financial_crime.fraud.rules", "retail_banking.cards.card_transactions"]
synonyms = ["fraud rules", "false positive", "declined payments"]
updated = 2026-09-14T00:00:00Z
+++

## Changing a card fraud rule

Each rule needs a review 30 days after it goes live. The review compares the fraud it stopped with the genuine purchases it declined. Turn off or tighten a rule that declines more than $20 of genuine purchases for every $1 of fraud it stops.

## Reading a declined payment

`decline_reason` says why a payment was declined. Only `SUSPECTED_FRAUD` comes from a fraud rule, and `rule_id` says which one. `fraud_status` says how it turned out: `CONFIRMED` was real fraud, and `CLEARED` was a genuine customer.
