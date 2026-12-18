"""Every table in the Larkfield demo: where it lives, its format, and its columns with their catalog comments."""

TABLES = {
    "group_shared.core.parties": ("PARQUET", "One row per real person known to the group", """
        party_id BIGINT | Group-wide person identifier
        full_name VARCHAR | Full name
        gender VARCHAR | F, M or X
        date_of_birth DATE | Date of birth
        city VARCHAR | Home city
        state VARCHAR | Home state
        is_test BOOLEAN | Internal test identity"""),
    "group_shared.core.party_links": ("PARQUET", "Matches business-line records to people", """
        link_id BIGINT | Link identifier
        party_id BIGINT | Person in group_shared.core.parties
        source_system VARCHAR | BANK or INSURANCE
        source_id BIGINT | customer_id for BANK, policyholder_id for INSURANCE
        match_score DOUBLE | Matching engine score, 0 to 1
        match_status VARCHAR | CONFIRMED or POSSIBLE"""),
    "group_shared.core.customer_value": ("PARQUET", "Customer lifetime value model output, by month and model version", """
        party_id BIGINT | Person
        as_of_month DATE | Month-end the value was calculated for
        model_version VARCHAR | Model version
        annual_contribution_cents BIGINT | Contribution over the last 12 months, in cents
        clv_5y_cents BIGINT | Five-year lifetime value, in cents"""),
    "retail_banking.core.customers": ("DELTA", "Retail bank customers", """
        customer_id BIGINT | Bank customer identifier
        full_name VARCHAR | Full name
        email VARCHAR | Email
        gender VARCHAR | F, M or X
        date_of_birth DATE | Date of birth
        city VARCHAR | Home city
        state VARCHAR | Home state
        segment VARCHAR | MASS, AFFLUENT or PREMIER
        status VARCHAR | Customer status
        is_test BOOLEAN | Internal test record
        opened_on DATE | Date the relationship opened"""),
    "retail_banking.core.accounts": ("DELTA", "Bank accounts", """
        account_id BIGINT | Account identifier
        customer_id BIGINT | Account holder
        product VARCHAR | CHECKING, CREDIT_CARD or SAVINGS
        balance_cents BIGINT | Current balance in cents; money owed for a credit card
        opened_on DATE | Opening date
        closed_on DATE | Closing date, empty if open"""),
    "retail_banking.cards.card_transactions": ("DELTA", "Debit and credit card postings since July 2025", """
        txn_id BIGINT | Transaction identifier
        account_id BIGINT | Account charged
        txn_ts TIMESTAMP | Transaction time
        txn_type VARCHAR | PURCHASE, ATM, FEE or INTEREST
        initiated_by VARCHAR | CUSTOMER or BANK
        channel VARCHAR | ONLINE, TAP, CHIP, ATM or SYSTEM
        merchant_category VARCHAR | Merchant category
        status VARCHAR | SETTLED, DECLINED or REVERSED
        decline_reason VARCHAR | Why it was declined, empty otherwise
        rule_id VARCHAR | Fraud rule that declined it, empty otherwise
        fraud_status VARCHAR | NONE, UNDER_REVIEW, CONFIRMED or CLEARED
        amount_cents BIGINT | Amount in cents"""),
    "retail_banking.payments.transfers": ("DELTA", "Money in and out of accounts since July 2025: transfers, wires and cash deposits", """
        transfer_id BIGINT | Transfer identifier
        account_id BIGINT | Our customer's account
        transfer_ts TIMESTAMP | Transfer time
        transfer_type VARCHAR | INSTANT, ACH, WIRE or CASH_DEPOSIT
        direction VARCHAR | IN or OUT, seen from account_id
        source_account VARCHAR | Where it came from: LFG- plus our account_id, EXT- for another bank, or CASH
        source_country VARCHAR | Country it came from
        destination_account VARCHAR | Where it went: LFG- plus our account_id, or EXT- for another bank
        destination_country VARCHAR | Country it went to
        amount_cents BIGINT | Amount in cents
        status VARCHAR | COMPLETED, BLOCKED or RETURNED
        fraud_status VARCHAR | NONE, UNDER_REVIEW, CONFIRMED or CLEARED
        device_id VARCHAR | Device that sent it, empty for money in"""),
    "retail_banking.lending.loans": ("DELTA", "Personal and auto loans, latest position", """
        loan_id BIGINT | Loan identifier
        customer_id BIGINT | Borrower
        product VARCHAR | PERSONAL or AUTO
        originated_on DATE | Origination date
        principal_cents BIGINT | Original amount in cents
        outstanding_cents BIGINT | Outstanding balance in cents
        days_past_due INTEGER | Days past due
        status VARCHAR | CURRENT, LATE, DEFAULT or CHARGED_OFF"""),
    "retail_banking.service.support_cases": ("DELTA", "Customer support cases, with the conversation", """
        case_id BIGINT | Support case identifier
        customer_id BIGINT | Customer who got in touch
        topic VARCHAR | What it is about
        channel VARCHAR | PHONE, CHAT, EMAIL or BRANCH
        priority VARCHAR | HIGH, MEDIUM or LOW
        opened_at TIMESTAMP | When the customer got in touch
        first_reply_at TIMESTAMP | When an agent first replied
        resolved_at TIMESTAMP | When it was resolved, empty if open
        status VARCHAR | OPEN or RESOLVED
        customer_message VARCHAR | What the customer wrote or said
        agent_notes VARCHAR | Agent's notes
        resolution VARCHAR | How it ended
        satisfaction_score INTEGER | 1 to 5, empty if not answered"""),
    "insurance.policy.policyholders": ("ICEBERG", "Insurance policyholders", """
        policyholder_id BIGINT | Policyholder identifier
        full_name VARCHAR | Full name
        email VARCHAR | Email
        date_of_birth DATE | Date of birth
        city VARCHAR | Home city
        state VARCHAR | Home state
        is_test BOOLEAN | Internal test record"""),
    "insurance.policy.policies": ("ICEBERG", "Policies, one row per 12-month term", """
        policy_id BIGINT | Policy term identifier
        policyholder_id BIGINT | Policyholder
        product VARCHAR | AUTO, HOME or RENTERS
        start_date DATE | First day of cover
        end_date DATE | Last day of cover
        cancelled_on DATE | Cancellation date, empty if not cancelled
        annual_premium_cents BIGINT | Premium for the full term, in cents"""),
    "insurance.claims.claims": ("ICEBERG", "Insurance claims, with the adjuster's notes", """
        claim_id BIGINT | Claim identifier
        policy_id BIGINT | Policy term claimed on
        cause VARCHAR | What caused the loss
        loss_date DATE | Date of the incident
        reported_date DATE | Date the claim was reported
        status VARCHAR | OPEN, SETTLED or WITHDRAWN
        paid_cents BIGINT | Paid to date, in cents
        case_reserve_cents BIGINT | Adjuster's estimate still to pay, in cents
        adjuster_notes VARCHAR | Adjuster's notes"""),
    "insurance.reference.weather_daily": ("ICEBERG", "Simulated daily weather by city", """
        weather_date DATE | Day
        city VARCHAR | City
        state VARCHAR | State
        event_name VARCHAR | Named weather event, empty on ordinary days
        low_temp_f DOUBLE | Lowest temperature, Fahrenheit
        rainfall_in DOUBLE | Rainfall, inches
        max_gust_mph DOUBLE | Strongest gust, miles per hour"""),
    "financial_crime.fraud.rules": ("PARQUET", "Card fraud rules in use", """
        rule_id VARCHAR | Rule identifier
        rule_name VARCHAR | Rule name
        live_from DATE | Date it went live
        description VARCHAR | What it declines"""),
    "financial_crime.aml.alerts": ("PARQUET", "Anti-money-laundering alerts", """
        alert_id BIGINT | Alert identifier
        transfer_id BIGINT | Transfer that raised it
        account_id BIGINT | Account it concerns
        scenario VARCHAR | HIGH_RISK_COUNTRY, RAPID_MOVEMENT or STRUCTURING
        created_at TIMESTAMP | Alert time
        disposition VARCHAR | FALSE_POSITIVE, PENDING or ESCALATED
        analyst_notes VARCHAR | Analyst's notes"""),
    "financial_crime.aml.country_risk": ("PARQUET", "Country risk ratings (the HIGH ones are invented countries)", """
        country VARCHAR | Country
        risk_rating VARCHAR | STANDARD or HIGH"""),
    "financial_crime.fraud.alerts": ("PARQUET", "Card transaction monitoring alerts", """
        alert_id BIGINT | Alert identifier
        txn_id BIGINT | Transaction that raised it
        created_at TIMESTAMP | Alert time
        score DOUBLE | Model score, 0 to 1
        disposition VARCHAR | FALSE_POSITIVE, ESCALATED or PENDING"""),
    "financial_crime.fraud.cases": ("PARQUET", "Fraud investigations, with the investigator's findings", """
        case_id BIGINT | Case identifier
        customer_id BIGINT | Bank customer the case concerns
        account_id BIGINT | Account the money left or arrived in
        evidence_type VARCHAR | CARD or TRANSFER
        evidence_id BIGINT | txn_id in card_transactions, or transfer_id in transfers
        customer_role VARCHAR | Customer's role in the case: VIC, SUS or MUL
        typology VARCHAR | Fraud type
        status VARCHAR | OPEN, CONFIRMED or DISMISSED
        loss_date DATE | Date the money was lost
        opened_on DATE | Date the case was opened
        gross_loss_cents BIGINT | Loss in cents
        recovered_cents BIGINT | Recovered so far in cents
        narrative VARCHAR | What happened
        findings VARCHAR | Investigator's findings"""),
}


def columns(full_name):
    """[(name, duckdb type, comment)] for a table."""
    lines = TABLES[full_name][2].strip().splitlines()
    return [(*line.split("|")[0].split(), line.split("|")[1].strip()) for line in lines]
