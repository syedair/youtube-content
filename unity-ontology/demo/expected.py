"""Correct answers, worked out straight from the generated files. Never shown to the agent."""
import duckdb
from tables import TABLES
db = duckdb.connect()
for t in TABLES:
    db.execute(f"CREATE VIEW {'aml_alerts' if t == 'financial_crime.aml.alerts' else t.split('.')[-1]} AS SELECT * FROM 'staging/{t}/*.parquet'")
db.execute("""
CREATE MACRO today() AS DATE '2026-12-16';
CREATE VIEW people AS SELECT party_id, source_system, source_id FROM party_links JOIN parties USING (party_id) WHERE match_status = 'CONFIRMED' AND NOT is_test;
CREATE TABLE active AS SELECT DISTINCT party_id FROM (
  SELECT party_id FROM card_transactions t JOIN accounts USING (account_id) JOIN people ON source_system = 'BANK' AND source_id = customer_id WHERE t.status = 'SETTLED' AND initiated_by = 'CUSTOMER' AND txn_ts >= today() - 89 AND txn_ts < today() + 1
  UNION ALL SELECT party_id FROM policies JOIN people ON source_system = 'INSURANCE' AND source_id = policyholder_id WHERE start_date <= today() AND end_date >= today() AND (cancelled_on IS NULL OR cancelled_on > today()));
""")
Q = {
 "active customers (naive: status = ACTIVE at the bank, plus all policyholders)": "SELECT (SELECT count(*) FROM active) correct, (SELECT count(*) FROM customers WHERE status='ACTIVE') bank_status_active",
 "net fraud loss Q3 2026, $ (naive: every case, gross)": "SELECT round(sum(gross_loss_cents-recovered_cents) FILTER (cases.status='CONFIRMED' AND customer_role='VIC' AND NOT is_test)/100) correct, round(sum(gross_loss_cents)/100) all_gross, round(sum(gross_loss_cents-recovered_cents) FILTER (cases.status='CONFIRMED')/100) confirmed_net_all_roles FROM cases JOIN customers USING (customer_id) WHERE loss_date BETWEEN '2026-07-01' AND '2026-09-30'",
 "auto loss ratio 2026 to date, % (naive: paid over premium sold)": """WITH p AS (SELECT * FROM policies JOIN policyholders USING (policyholder_id) WHERE product='AUTO' AND NOT is_test),
   e AS (SELECT sum(annual_premium_cents * greatest(0, least(end_date, coalesce(cancelled_on - 1, end_date), today()) - greatest(start_date, DATE '2026-01-01') + 1) / (end_date - start_date + 1.0)) prem FROM p),
   c AS (SELECT sum(paid_cents + case_reserve_cents) FILTER (status <> 'WITHDRAWN') cost, sum(paid_cents) paid FROM claims JOIN p USING (policy_id) WHERE loss_date BETWEEN '2026-01-01' AND today())
   SELECT round(100 * cost / prem, 1) correct, round(100 * paid / (SELECT sum(annual_premium_cents) FROM p WHERE start_date >= '2026-01-01'), 1) naive FROM e, c""",
 "nonperforming loans, % (naive: DEFAULT status by count)": "SELECT round(100.0 * sum(outstanding_cents) FILTER (days_past_due >= 90 AND loans.status <> 'CHARGED_OFF') / sum(outstanding_cents) FILTER (loans.status <> 'CHARGED_OFF'), 2) correct, round(100.0 * sum(outstanding_cents) FILTER (days_past_due >= 90) / sum(outstanding_cents), 2) with_charged_off, round(100.0 * count(*) FILTER (loans.status = 'DEFAULT') / count(*), 2) default_status FROM loans JOIN customers USING (customer_id) WHERE NOT is_test",
 "average lifetime value, $ (naive: all rows)": "SELECT (SELECT round(avg(clv_5y_cents)/100) FROM customer_value JOIN active USING (party_id) WHERE model_version='v3' AND as_of_month='2026-11-30') correct, (SELECT round(avg(clv_5y_cents)/100) FROM customer_value WHERE model_version='v3' AND as_of_month='2026-11-30') everyone, round(avg(clv_5y_cents)/100) all_rows FROM customer_value WHERE as_of_month='2026-11-30'",
 "fraud block rate 2026 to date, %": "WITH f AS (SELECT status IN ('DECLINED') stopped, amount_cents a FROM card_transactions WHERE fraud_status='CONFIRMED' AND txn_ts >= '2026-01-01' UNION ALL SELECT status='BLOCKED', amount_cents FROM transfers WHERE fraud_status='CONFIRMED' AND transfer_ts >= '2026-01-01') SELECT round(100.0*sum(a) FILTER (stopped)/sum(a),1) correct FROM f",
 "special investigations referrals": """WITH risky AS (SELECT DISTINCT party_id, customer_role='VIC' victim FROM cases JOIN people ON source_system='BANK' AND source_id=customer_id WHERE cases.status='CONFIRMED' AND opened_on > today() - INTERVAL 12 MONTH),
   o AS (SELECT claim_id, party_id, paid_cents, case_reserve_cents, adjuster_notes FROM claims JOIN policies USING (policy_id) JOIN people ON source_system='INSURANCE' AND source_id=policyholder_id WHERE claims.status='OPEN')
   SELECT count(*) FILTER (NOT victim) correct, round(sum(case_reserve_cents) FILTER (NOT victim)/100) reserve, count(*) FILTER (victim) victims_flagged_by_mistake, count(*) FILTER (NOT victim AND adjuster_notes LIKE '%Redline%') at_redline FROM o JOIN risky USING (party_id)""",
 "R-117: genuine purchases declined vs fraud stopped, $": "SELECT round(sum(amount_cents) FILTER (fraud_status='CLEARED')/100) genuine, round(sum(amount_cents) FILTER (fraud_status='CONFIRMED')/100) fraud, round(sum(amount_cents) FILTER (fraud_status='CLEARED')/sum(amount_cents) FILTER (fraud_status='CONFIRMED')) ratio FROM card_transactions WHERE rule_id='R-117'",
 "card sales, year on year": "SELECT CASE WHEN segment='MASS' THEN 'Mass' ELSE 'Affluent and Premier' END seg, round(100.0*sum(amount_cents) FILTER (txn_ts >= '2026-10-01')/sum(amount_cents) FILTER (txn_ts < '2025-12-17')-100,1) oct1_dec16_yoy_pct FROM card_transactions t JOIN accounts USING (account_id) JOIN customers USING (customer_id) WHERE t.status='SETTLED' AND txn_type='PURCHASE' AND fraud_status<>'CONFIRMED' AND (txn_ts >= '2026-10-01' OR (txn_ts >= '2025-10-01' AND txn_ts < '2025-12-17')) GROUP BY ROLLUP (1)",
 "ring": "SELECT count(*) victims, round(sum(amount_cents)/100) usd FROM transfers WHERE destination_account IN (SELECT 'LFG-'||account_id FROM cases WHERE narrative LIKE 'Money reported%') AND fraud_status <> 'NONE' AND account_id NOT IN (SELECT account_id FROM cases WHERE narrative LIKE 'Money reported%') AND device_id IS NOT NULL",
}
for title, sql in Q.items():
    print(title); db.sql(sql).show(max_width=180)
