+++
tables = ["financial_crime.aml.alerts", "financial_crime.aml.country_risk"]
synonyms = ["anti-money laundering", "AML", "suspicious activity"]
updated = 2026-10-12T00:00:00Z
+++

## Reviewing a money laundering alert

Before closing an alert as a false positive, check where the money came from, not only where it went. Look at the incoming transfers for the 48 hours before. Two or more alerts on one account within 14 days must go to a senior analyst.

## Structuring

Structuring means splitting cash into deposits below $10,000 to avoid a currency transaction report. Look for three or more cash deposits between $9,000 and $10,000 in one account within 14 days. One deposit in that range is not enough.

## High-risk countries

A transfer is high risk when the source or destination country is rated `HIGH` in `financial_crime.aml.country_risk`. A high-risk transfer is a reason to look closer. It is not proof of a crime, and most are family payments.
