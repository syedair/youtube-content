+++
tables = ["retail_banking.core.customers", "retail_banking.lending.loans"]
synonyms = ["bank customer status", "charge-off"]
updated = 2026-03-20T00:00:00Z
+++

## Customer status in the bank system

`status` is set when the relationship opens and changes only when someone updates it by hand. `ACTIVE` does not mean that the customer has used the bank lately. Retail Banking counts a customer as active after any purchase or cash withdrawal in the last 90 days. That count covers the bank only.

## Late loans and charge-offs

A loan is charged off once it is more than 120 days past due. The `DEFAULT` status is used only after a loan goes to the legal team, so it misses many loans that are 90 days late.
