+++
tables = ["retail_banking.cards.card_transactions", "retail_banking.core.accounts", "retail_banking.core.customers"]
synonyms = ["why are sales down", "sales drop", "revenue decline", "card sales review"]
updated = 2026-07-08T00:00:00Z
+++

## Finding out why card sales fell

1. **Compare with last year.** Sales are seasonal, so compare the same days a year apart, never one month with the month before.
2. **Find where it fell.** Split by customer segment, channel and merchant category. A drop in one group points to a cause.
3. **Split customers from spending.** Is it fewer customers buying, or the same customers spending less?
4. **Check declined payments.** Compare decline reasons before and after the drop. For `SUSPECTED_FRAUD`, check `rule_id` against each rule's go-live date in `financial_crime.fraud.rules`.
5. **Listen to customers.** Read recent support cases on the same topic.
6. **Weigh the trade-off.** Compare the fraud that was stopped with the genuine purchases that were declined.

Finish with the cause, the cost so far and one recommendation.
