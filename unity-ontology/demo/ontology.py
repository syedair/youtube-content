"""The curated ontology: domains, published definitions, and the classes and relationships that join the businesses."""

DOMAINS = {
    "group": ("Group", "Definitions shared by every Larkfield business", ["group_shared.core"]),
    "retail-banking": ("Retail banking", "Cards, accounts, payments, loans and support", ["retail_banking.core", "retail_banking.cards", "retail_banking.payments", "retail_banking.lending", "retail_banking.service"]),
    "insurance": ("Insurance", "Auto, home and renters insurance", ["insurance.policy", "insurance.claims", "insurance.reference"]),
    "financial-crime": ("Financial crime", "Fraud and anti-money-laundering", ["financial_crime.fraud", "financial_crime.aml"]),
}
LINKS, VALUE, PARTIES = "group_shared.core.party_links", "group_shared.core.customer_value", "group_shared.core.parties"
CUSTOMERS, ACCOUNTS, TXNS = "retail_banking.core.customers", "retail_banking.core.accounts", "retail_banking.cards.card_transactions"
TRANSFERS, LOANS, SUPPORT = "retail_banking.payments.transfers", "retail_banking.lending.loans", "retail_banking.service.support_cases"
HOLDERS, POLICIES, CLAIMS = "insurance.policy.policyholders", "insurance.policy.policies", "insurance.claims.claims"
CASES, RULES = "financial_crime.fraud.cases", "financial_crime.fraud.rules"
NO_TEST = "Leave out test records, where `is_test` is true."

# domain, name, synonyms, one-line description, body, tables
PAGES = [
    ("group", "Active customer", ["active customers", "customer count"], "A person who used the bank in the last 90 days or has insurance in force.",
     f"""This is the group definition. Use it for any customer count that covers more than one business.

Count **people**, not records. A person is active on a date when at least one of these is true:

- **Bank:** they made a settled card purchase or cash withdrawal (`initiated_by` is `CUSTOMER`) on any of their accounts in the 90 days ending on that date.
- **Insurance:** they hold a policy that has started, has not ended and has not been cancelled by that date.

Someone who does both counts once. Match records to people through `party_links`, using `CONFIRMED` links only. {NO_TEST} Do not use `customers.status`.""", [PARTIES, LINKS, CUSTOMERS, ACCOUNTS, TXNS, HOLDERS, POLICIES]),
    ("group", "Customer lifetime value", ["CLV", "LTV", "lifetime value"], "The profit we expect from a person over the next five years, after they may leave.",
     f"""Use `clv_5y_cents` from `customer_value`, with `model_version` `v3` and the latest `as_of_month`. Model `v2` is being retired. It ignores customers leaving and runs about 75% too high, but it still writes rows each month, so always filter to one version.

Report the average across **active customers** (see that definition), not across everyone on file. {NO_TEST}""", [VALUE, PARTIES, LINKS]),
    ("retail-banking", "Card sales", ["card revenue", "card spend", "card spending", "sales"], "Genuine purchases that customers completed on our cards.",
     f"""The sum of `amount_cents` for `PURCHASE` postings with status `SETTLED`, leaving out confirmed fraud (`fraud_status` is `CONFIRMED`). Cash withdrawals, fees and interest are not sales. {NO_TEST}

Sales are seasonal. Compare a period with the **same days a year earlier**.""", [TXNS, ACCOUNTS, CUSTOMERS]),
    ("retail-banking", "Nonperforming loan ratio", ["NPL", "NPL ratio", "bad loans", "default rate"], "The share of loan balances that are 90 or more days past due.",
     f"""Outstanding balance on loans 90 or more days past due, divided by the outstanding balance on all loans. Leave charged-off loans out of both sides. Measure balances, not the number of loans, and use `days_past_due`, not the `DEFAULT` status. {NO_TEST}""", [LOANS, CUSTOMERS]),
    ("insurance", "Loss ratio", ["incurred loss ratio", "claims ratio"], "Claims cost divided by the premium earned in the same period.",
     f"""**Claims cost** is `paid_cents` plus `case_reserve_cents` for claims with a `loss_date` in the period. Leave out withdrawn claims.

**Earned premium** spreads each policy's `annual_premium_cents` evenly over the days from `start_date` to `end_date` and counts only the days of cover inside the period. Cover stops the day before `cancelled_on`.

Never divide by the full premium of the policies sold. {NO_TEST}""", [CLAIMS, POLICIES, HOLDERS]),
    ("financial-crime", "Net fraud loss", ["fraud loss", "fraud losses", "cost of fraud"], "Money our customers lost to confirmed fraud, after what we recovered.",
     f"""`gross_loss_cents` minus `recovered_cents` for cases with status `CONFIRMED` where the customer is a victim (`customer_role` is `VIC`). Use `loss_date` to choose the period, not `opened_on`. First-party fraud and mule cases are reported under credit losses and money laundering instead. {NO_TEST}""", [CASES, CUSTOMERS]),
    ("financial-crime", "Fraud block rate", ["block rate", "fraud prevention rate", "fraud stopped"], "The share of attempted fraud, by value, that we stopped.",
     """Confirmed fraud that was stopped, divided by all confirmed fraud attempts (stopped plus completed). Measure dollars and add cards and transfers together.

- **Stopped:** `fraud_status` is `CONFIRMED` and the payment was `DECLINED` (cards) or `BLOCKED` (transfers).
- **Got through:** `fraud_status` is `CONFIRMED` and the payment was `SETTLED` (cards) or `COMPLETED` (transfers).

Payments that were stopped and later `CLEARED` are false declines. They never count as fraud stopped.

The fraud team also has a model, `financial_crime.fraud.card_fraud_score`. It ranks online payments by risk. It isn't part of this rate.""", [TXNS, TRANSFERS]),
    ("financial-crime", "False decline", ["false declines", "false positive", "wrongly declined"], "A genuine card payment that a fraud rule declined.",
     """A card payment with `decline_reason` `SUSPECTED_FRAUD` and `fraud_status` `CLEARED`. To judge a rule, divide the dollars of genuine purchases it declined by the dollars of confirmed fraud it stopped. Above 20 to 1, the rule must be changed.""", [TXNS, RULES]),
    ("financial-crime", "Special investigations referral", ["SIU referral", "insurance fraud referral", "linked claims"], "An open insurance claim from a person we confirmed as a fraud suspect or money mule at the bank.",
     f"""Refer a claim when all of these are true:

- The claim is `OPEN`.
- The policyholder and the bank customer are the same person, through `CONFIRMED` links in `party_links` on both sides.
- That customer has a `CONFIRMED` fraud case, opened on or after the same day last year, with `customer_role` `SUS` or `MUL`.

**Never refer a claim because its owner was a fraud victim.** A referral asks for a closer look. It is not a reason to reject a claim. {NO_TEST}""", [CASES, LINKS, CLAIMS, POLICIES]),
]

CLASSES = {
    "Person": ("A real person known to the group, whichever business they use.", PARTIES, None, ["party_id"]),
    "Bank customer": ("A person's record at the bank.", CUSTOMERS, "Person", ["customer_id", "segment"]),
    "Policyholder": ("A person's record at the insurer.", HOLDERS, "Person", ["policyholder_id"]),
    "Account": ("A checking, savings or credit card account.", ACCOUNTS, None, ["product"]),
    "Card payment": ("One posting on a debit or credit card.", TXNS, None, ["fraud_status", "rule_id"]),
    "Transfer": ("Money moving in or out of an account.", TRANSFERS, None, ["destination_account", "device_id"]),
    "Loan": ("A personal or auto loan.", LOANS, None, ["days_past_due"]),
    "Support case": ("A customer's question or complaint.", SUPPORT, None, ["topic"]),
    "Fraud case": ("An investigation into one loss.", CASES, None, ["customer_role"]),
    "Policy": ("One 12-month term of insurance.", POLICIES, None, ["product"]),
    "Claim": ("A request for payment under a policy.", CLAIMS, None, ["cause"]),
}
RELATIONSHIPS = [
    ("is the same person as", "Bank customer", "Policyholder", "ONE_TO_ONE", "Joined through party_links: source_id to party_id on both sides, with match_status CONFIRMED."),
    ("holds", "Bank customer", "Account", "ONE_TO_MANY", "accounts.customer_id to customers.customer_id."),
    ("was charged to", "Card payment", "Account", "MANY_TO_ONE", "card_transactions.account_id to accounts.account_id."),
    ("moved money for", "Transfer", "Account", "MANY_TO_ONE", "transfers.account_id to accounts.account_id. An LFG- account in source or destination is LFG- plus account_id."),
    ("was borrowed by", "Loan", "Bank customer", "MANY_TO_ONE", "loans.customer_id to customers.customer_id."),
    ("was raised by", "Support case", "Bank customer", "MANY_TO_ONE", "support_cases.customer_id to customers.customer_id."),
    ("concerns", "Fraud case", "Bank customer", "MANY_TO_ONE", "cases.customer_id to customers.customer_id. Check customer_role before drawing any conclusion."),
    ("has card evidence", "Fraud case", "Card payment", "ONE_TO_ONE", "cases.evidence_id to card_transactions.txn_id when evidence_type is CARD."),
    ("has transfer evidence", "Fraud case", "Transfer", "ONE_TO_ONE", "cases.evidence_id to transfers.transfer_id when evidence_type is TRANSFER."),
    ("covers", "Policy", "Policyholder", "MANY_TO_ONE", "policies.policyholder_id to policyholders.policyholder_id."),
    ("was made under", "Claim", "Policy", "MANY_TO_ONE", "claims.policy_id to policies.policy_id."),
]
DATATYPES = {"BIGINT": "INT", "INTEGER": "INT", "VARCHAR": "STRING", "DOUBLE": "DECIMAL", "DATE": "DATE", "BOOLEAN": "BOOLEAN", "TIMESTAMP": "DATETIME"}

# Who can read what. Everyone can read the definitions; only tables are restricted.
EVERYTHING = ["group_shared", "retail_banking", "insurance", "financial_crime"]
USERS = {
    "investigator": ("fraud.investigator@larkfield.example", EVERYTHING),
    "cfo": ("cfo@larkfield.example", ["group_shared", "retail_banking", "insurance", "financial_crime.fraud.rules", "financial_crime.fraud.alerts"]),
    "claims": ("claims.analyst@larkfield.example", ["group_shared", "insurance"]),
}
