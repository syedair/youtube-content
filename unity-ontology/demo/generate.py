"""Generate the Larkfield Financial Group data into staging/. Everything is invented. Same settings, same data.

SCALE=1 gives about 85 million card postings and 5 million transfers.
  [AS_OF=2026-12-16] uv run --no-project --with duckdb==2.0.1 --with pyarrow python generate.py [scale]
"""
import os
import shutil
import sys
import time
from pathlib import Path

import duckdb
import pyarrow as pa

import texts
from tables import TABLES, columns

SCALE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
AS_OF = os.environ.get("AS_OF", "2026-12-16")  # last day of data
OUT = Path(__file__).resolve().parent / "staging"
PARTIES = int(780_000 * SCALE) // 780 * 780
BANK = PARTIES * 600 // 780  # people 1..BANK bank with us
INS_FROM = PARTIES * 480 // 780 + 1  # people from here on hold insurance, so 120 of every 780 do both
INS = PARTIES - INS_FROM + 1

# city, state, share of customers, average low in Fahrenheit, seasonal swing
CITIES = [("New York", "NY", 10, 48, 22), ("Los Angeles", "CA", 8, 57, 8), ("Chicago", "IL", 7, 42, 25), ("Dallas", "TX", 7, 56, 21), ("Houston", "TX", 6.5, 61, 17),
          ("Atlanta", "GA", 6, 54, 18), ("Miami", "FL", 5.5, 71, 8), ("Philadelphia", "PA", 5, 47, 21), ("Washington", "DC", 4.5, 49, 21), ("Phoenix", "AZ", 4.5, 64, 21),
          ("Boston", "MA", 4.5, 44, 21), ("San Francisco", "CA", 4, 51, 5), ("Seattle", "WA", 3.5, 45, 10), ("Tampa", "FL", 3.5, 65, 13), ("Minneapolis", "MN", 3, 38, 29),
          ("Denver", "CO", 3, 37, 22), ("Charlotte", "NC", 3, 50, 19), ("Nashville", "TN", 2.5, 50, 20), ("Columbus", "OH", 2.5, 43, 22), ("St. Louis", "MO", 2, 48, 23),
          ("Kansas City", "MO", 2, 45, 25), ("Portland", "OR", 2, 46, 11), ("New Orleans", "LA", 1.5, 62, 16)]

started = time.time()
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir()
db = duckdb.connect(str(OUT / "work.duckdb"))
db.execute("SET preserve_insertion_order = false; SET memory_limit = '10GB'")
db.execute(f"CREATE MACRO as_of_date() AS DATE '{AS_OF}'")
db.execute("""
CREATE MACRO r(id, salt) AS (hash(id, salt) % 1000003)::DOUBLE / 1000003;
CREATE MACRO pick(list, id, salt) AS list[1 + floor(r(id, salt) * len(list))::INT];
CREATE MACRO slot_of(id, salt) AS (hash(id, salt) % 20000)::BIGINT;
CREATE TABLE names AS SELECT
 ['Aisha','Carla','Elena','Grace','Imani','Kavya','Maya','Olivia','Rosa','Tara','Emily','Ximena','Zoe','Bianca','Hannah','Sofia','Linda','Denise','Megan','Priya'] ff,
 ['Ben','Dev','Marcus','Hugo','Jonas','Liam','Nikhil','Pavel','Samir','Omar','Luis','Aidan','Caleb','Emeka','Oscar','Theo','Robert','Darnell','Kevin','Wei'] fm,
 ['Adeyemi','Barker','Castillo','Dawson','Evans','Fischer','Goldsmith','Hughes','Iqbal','Jansen','Kowalski','Lindqvist','Murphy','Novak','Okafor','Patel','Quigley','Ramirez',
  'Silva','Thompson','Ueda','Vargas','Walsh','Xu','Young','Zhang','Ashworth','Byrne','Coleman','Delgado','Eriksen','Fontaine','Garcia','Nguyen','Washington','Brooks'] l;
CREATE TABLE city_list (n INT, city VARCHAR, state VARCHAR, w DOUBLE, low DOUBLE, swing DOUBLE);
""")
db.executemany("INSERT INTO city_list VALUES (?, ?, ?, ?, ?, ?)", [(i, *c) for i, c in enumerate(CITIES, 1)])

db.execute(f"""
CREATE TABLE cities AS SELECT city, state, low, swing, coalesce(sum(w) OVER (ORDER BY n ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) / total lo,
  CASE WHEN n = {len(CITIES)} THEN 2 ELSE sum(w) OVER (ORDER BY n) / total END hi FROM city_list, (SELECT sum(w) total FROM city_list);
CREATE TABLE parties AS SELECT i::BIGINT party_id,
  CASE WHEN r(i, 'g') < 0.505 OR (r(i, 'g') > 0.99 AND r(i, 'x') < 0.5) THEN pick(ff, i, 'f') ELSE pick(fm, i, 'f') END || ' ' || pick(l, i, 'l') full_name,
  CASE WHEN r(i, 'g') < 0.505 THEN 'F' WHEN r(i, 'g') < 0.99 THEN 'M' ELSE 'X' END gender,
  -- Adult age profile: 18-24 11%, 25-34 18%, 35-44 18%, 45-54 17%, 55-64 15%, 65-74 12%, 75-92 9%.
  as_of_date() - ((CASE WHEN r(i, 'ab') < 0.11 THEN 18.1 + r(i, 'ay') * 6.9 WHEN r(i, 'ab') < 0.29 THEN 25 + r(i, 'ay') * 10 WHEN r(i, 'ab') < 0.47 THEN 35 + r(i, 'ay') * 10
    WHEN r(i, 'ab') < 0.64 THEN 45 + r(i, 'ay') * 10 WHEN r(i, 'ab') < 0.79 THEN 55 + r(i, 'ay') * 10 WHEN r(i, 'ab') < 0.91 THEN 65 + r(i, 'ay') * 10 ELSE 75 + r(i, 'ay') * 17 END) * 365.25)::INT date_of_birth,
  city, state, r(i, 'test') < 0.0015 is_test FROM range(1, {PARTIES + 1}) t(i) JOIN cities ON r(i, 'city') >= lo AND r(i, 'city') < hi, names;
CREATE TABLE customers AS SELECT 10000000 + (party_id * 7919) % {BANK} customer_id, full_name,
  lower(replace(full_name, ' ', '.')) || party_id || CASE WHEN is_test THEN '@test.larkfield.example' ELSE '@mail.example' END email,
  gender, date_of_birth, (as_of_date() - date_of_birth) / 365.25 age, city, state,
  CASE WHEN r(party_id, 'seg') < 0.78 THEN 'MASS' WHEN r(party_id, 'seg') < 0.95 THEN 'AFFLUENT' ELSE 'PREMIER' END segment,
  CASE WHEN r(party_id, 'st') < 0.88 THEN 'ACTIVE' WHEN r(party_id, 'st') < 0.95 THEN 'DORMANT' ELSE 'CLOSED' END status,
  is_test, greatest(DATE '2008-01-01' + (r(party_id, 'o') * 6500)::INT, date_of_birth + 6575) opened_on, party_id FROM parties WHERE party_id <= {BANK};
CREATE TABLE policyholders AS SELECT 50000000 + ((party_id - {INS_FROM}) * 7907) % {INS} policyholder_id, full_name,
  lower(replace(full_name, ' ', '_')) || (party_id % 997) || CASE WHEN is_test THEN '@test.larkfield.example' ELSE '@post.example' END email,
  date_of_birth, city, state, is_test, party_id FROM parties WHERE party_id >= {INS_FROM};
CREATE TABLE party_links AS SELECT row_number() OVER (ORDER BY source_system, source_id, match_status, party_id) link_id, * FROM (
  SELECT party_id, 'BANK' source_system, customer_id source_id, round(0.95 + 0.05 * r(customer_id, 'ms'), 3) match_score, 'CONFIRMED' match_status FROM customers
  UNION ALL SELECT party_id, 'INSURANCE', policyholder_id, round(0.95 + 0.05 * r(policyholder_id, 'ms'), 3), 'CONFIRMED' FROM policyholders
  -- A look-alike: the matching engine also suggests somebody else, and nobody has confirmed it.
  UNION ALL SELECT 1 + (hash(policyholder_id, 'wrong') % {BANK})::BIGINT, 'INSURANCE', policyholder_id,
    round(0.6 + 0.3 * r(policyholder_id, 'ws'), 3), 'POSSIBLE' FROM policyholders WHERE r(policyholder_id, 'w') < 0.12);
CREATE TABLE accounts AS SELECT 200000000 + row_number() OVER (ORDER BY hash(customer_id, p)) account_id, customer_id, p product,
  CASE WHEN status = 'CLOSED' THEN 0 ELSE ((CASE p WHEN 'CHECKING' THEN 4200 WHEN 'SAVINGS' THEN 13500 ELSE 2300 END) * 100 * -ln(1 - r(customer_id, p || 'bal'))
    * CASE segment WHEN 'PREMIER' THEN 5 WHEN 'AFFLUENT' THEN 2.2 ELSE 0.75 END * CASE WHEN age < 30 THEN 0.5 WHEN age < 60 THEN 1 ELSE 1.4 END)::BIGINT END balance_cents,
  opened_on, CASE WHEN status = 'CLOSED' THEN DATE '2025-06-01' + (r(customer_id, 'cl') * 150)::INT END closed_on
  FROM customers, (VALUES ('CHECKING', 1.0), ('CREDIT_CARD', 0.45), ('SAVINGS', 0.35)) v(p, share) WHERE r(customer_id, p) < share;
""")

# Weighted calendars. Each kind gets 20,000 slots shared out by weight, so a random slot is a seasonally weighted day.
db.execute("""
CREATE TABLE calendar AS SELECT d::DATE d, month(d) m, isodow(d) dow, day(d) dom FROM generate_series(DATE '2025-01-01', as_of_date(), INTERVAL 1 DAY) t(d);
CREATE TABLE weights AS
  -- Cards: busier Fridays and Saturdays, paydays on the 1st and 15th, the holiday and Black Friday peaks, summer, a quiet January.
  SELECT 'card' kind, d, (CASE dow WHEN 5 THEN 1.25 WHEN 6 THEN 1.35 WHEN 7 THEN 0.95 WHEN 1 THEN 0.85 ELSE 1 END)
    * (CASE m WHEN 12 THEN 1.35 WHEN 1 THEN 0.8 WHEN 2 THEN 0.88 WHEN 7 THEN 1.12 WHEN 8 THEN 1.1 WHEN 11 THEN 1.15 ELSE 1 END)
    * (CASE WHEN dom IN (1, 2, 15, 16) THEN 1.25 ELSE 1 END) * (CASE WHEN m = 12 AND dom BETWEEN 12 AND 24 THEN 1.25 ELSE 1 END)
    * (CASE WHEN d BETWEEN DATE '2026-11-27' AND DATE '2026-11-30' OR d BETWEEN DATE '2025-11-28' AND DATE '2025-12-01' THEN 1.9 ELSE 1 END) w FROM calendar WHERE d >= DATE '2025-07-01'
  -- Online card fraud follows the shopping peaks.
  UNION ALL SELECT 'card_fraud', d, (CASE m WHEN 12 THEN 2.1 WHEN 11 THEN 1.5 WHEN 1 THEN 1.3 ELSE 1 END)
    * (CASE WHEN d BETWEEN DATE '2026-11-27' AND DATE '2026-11-30' THEN 2.5 ELSE 1 END) FROM calendar WHERE d >= DATE '2025-12-01'
  -- A wave of fake "bank fraud team" calls in August 2026.
  UNION ALL SELECT 'scam', d, CASE WHEN d BETWEEN DATE '2026-08-03' AND DATE '2026-08-30' THEN 6 ELSE 1 END FROM calendar WHERE d >= DATE '2025-12-01'
  UNION ALL SELECT 'transfer', d, CASE WHEN dom IN (1, 2, 15, 16) THEN 2.2 WHEN dow > 5 THEN 0.6 ELSE 1 END FROM calendar WHERE d >= DATE '2025-07-01'
  UNION ALL SELECT 'payday', d, CASE WHEN dom IN (1, 15) THEN 30 WHEN dow = 5 THEN 5 ELSE 0.2 END FROM calendar WHERE d >= DATE '2025-07-01'
  UNION ALL SELECT 'flat', d, 1 FROM calendar WHERE d >= DATE '2025-12-01'
  UNION ALL SELECT 'weekday', d, CASE WHEN dow = 1 THEN 1.4 WHEN dow > 5 THEN 0.45 ELSE 1 END FROM calendar WHERE d >= DATE '2025-12-01'
  -- The app went down on 6 and 7 October 2026.
  UNION ALL SELECT 'app', d, CASE WHEN d IN (DATE '2026-10-06', DATE '2026-10-07') THEN 45 WHEN dow > 5 THEN 0.6 ELSE 1 END FROM calendar WHERE d >= DATE '2025-12-01'
  -- People move home in summer and buy cars in spring.
  UNION ALL SELECT 'AUTO', d, CASE WHEN m IN (3, 4, 5) THEN 1.5 ELSE 1 END FROM calendar
  UNION ALL SELECT 'HOME', d, CASE WHEN m IN (5, 6, 7, 8) THEN 1.6 ELSE 1 END FROM calendar
  UNION ALL SELECT 'RENTERS', d, CASE WHEN m IN (8, 9) THEN 2 ELSE 1 END FROM calendar;
CREATE TABLE slots AS SELECT d, kind || slot AS slot_key FROM (SELECT kind, d, unnest(range(a, b)) slot FROM (
  SELECT kind, d, round(20000 * coalesce(sum(w) OVER before, 0) / sum(w) OVER (PARTITION BY kind))::INT a,
    round(20000 * sum(w) OVER (PARTITION BY kind ORDER BY d) / sum(w) OVER (PARTITION BY kind))::INT b FROM weights
  WINDOW before AS (PARTITION BY kind ORDER BY d ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)));
""")

# Fraud: about 2% of customers are victims in a year and 0.3% are suspects or mules.
db.execute(f"""
CREATE TABLE cases_base AS SELECT 800000000 + row_number() OVER (ORDER BY hash(customer_id, 'case')) case_id, customer_id, party_id, customer_role, typology,
    CASE WHEN r(customer_id, 'cs') < 0.62 THEN 'CONFIRMED' WHEN r(customer_id, 'cs') < 0.74 THEN 'OPEN' ELSE 'DISMISSED' END status,
    loss_date, least(loss_date + (-ln(1 - r(customer_id, 'lag')) * 8)::INT, as_of_date()) opened_on, gross gross_loss_cents,
    CASE WHEN r(customer_id, 'rec') < 0.35 THEN 0 ELSE (gross * (0.2 + 0.75 * r(customer_id, 'rp')))::BIGINT END recovered_cents
  FROM (SELECT customer_id, party_id, customer_role, typology, d loss_date, (CASE typology
        WHEN 'CARD_NOT_PRESENT' THEN 1800 - ln(1 - u) * 19000 WHEN 'ACCOUNT_TAKEOVER' THEN 10000 - ln(1 - u) * 110000
        WHEN 'PAYMENT_SCAM' THEN (15000 - ln(1 - u) * 190000) * CASE WHEN age >= 65 THEN 1.9 ELSE 1 END
        WHEN 'FIRST_PARTY' THEN 25000 - ln(1 - u) * 330000 ELSE 12000 - ln(1 - u) * 210000 END)::BIGINT gross
      FROM (SELECT customer_id, party_id, age, r(customer_id, 'gl') u, CASE WHEN c < 0.020 THEN 'VIC' WHEN c < 0.0215 THEN 'SUS' ELSE 'MUL' END customer_role,
          CASE WHEN c < 0.015 THEN 'CARD_NOT_PRESENT' WHEN c < 0.0175 THEN 'ACCOUNT_TAKEOVER' WHEN c < 0.020 THEN 'PAYMENT_SCAM' WHEN c < 0.0215 THEN 'FIRST_PARTY' ELSE 'MULE_ACCOUNT' END typology
        FROM (SELECT *, r(customer_id, 'hascase') c FROM customers WHERE status <> 'CLOSED')
        WHERE c < 0.0215 + CASE WHEN age < 30 THEN 0.0055 ELSE 0.0008 END) -- mule accounts are mostly opened by younger people
      JOIN slots ON slot_key = (CASE typology WHEN 'CARD_NOT_PRESENT' THEN 'card_fraud' WHEN 'PAYMENT_SCAM' THEN 'scam' ELSE 'flat' END) || slot_of(customer_id, 'ld'));
CREATE TABLE checking AS SELECT c.customer_id, account_id, party_id, age, segment, c.opened_on FROM accounts a JOIN customers c USING (customer_id) WHERE product = 'CHECKING' AND status <> 'CLOSED';
-- The August ring: 24 mule accounts run from three devices. Number 1 collects and sends the money abroad.
CREATE TABLE ring AS SELECT row_number() OVER (ORDER BY (party_id >= {INS_FROM}) DESC, hash(customer_id, 'ring')) n, customer_id, account_id FROM cases_base JOIN checking USING (customer_id, party_id)
  WHERE customer_role = 'MUL' QUALIFY n <= 24;
UPDATE cases_base SET status = CASE WHEN n <= 15 THEN 'CONFIRMED' ELSE 'OPEN' END, loss_date = DATE '2026-08-05' + n::INT, opened_on = DATE '2026-09-01' + n::INT FROM ring WHERE ring.customer_id = cases_base.customer_id;
""")

# Two thirds of open customers use their cards. Some start during the period and about as many stop.
db.execute("""
CREATE TABLE spenders AS SELECT c.account_id debit, cc.account_id credit, age, segment, CASE segment WHEN 'PREMIER' THEN 2.0 WHEN 'AFFLUENT' THEN 1.4 ELSE 1 END wealth,
    (1.4 * (40 + r(customer_id, 'n') * 250) * CASE WHEN age < 25 THEN 0.9 WHEN age < 55 THEN 1.2 WHEN age < 70 THEN 0.9 ELSE 0.55 END)::INT n,
    CASE WHEN r(customer_id, 'join') < 0.22 THEN DATE '2025-07-01' + (r(customer_id, 'from') * 480)::INT ELSE DATE '2025-07-01' END start_on,
    CASE WHEN r(customer_id, 'lapse') < 0.18 THEN DATE '2025-07-01' + 30 + (r(customer_id, 'stop') * 500)::INT ELSE as_of_date() END stop_on
  FROM checking c LEFT JOIN (SELECT customer_id, account_id FROM accounts WHERE product = 'CREDIT_CARD') cc USING (customer_id) WHERE r(customer_id, 'spend') < 0.66;
CREATE TABLE raw_txns AS
  SELECT * EXCLUDE (wealth, d), ((60 - ln(1 - r(k, 'am')) * 100 * CASE merchant_category WHEN 'GROCERY' THEN 46 WHEN 'DINING' THEN 31 WHEN 'TRANSPORT' THEN 14 WHEN 'GAS' THEN 41
      WHEN 'CLOTHING' THEN 62 WHEN 'TRAVEL' THEN 210 WHEN 'ELECTRONICS' THEN 130 WHEN 'HEALTH' THEN 38 WHEN 'UTILITIES' THEN 96 WHEN 'GIFTS' THEN 48 ELSE 80 END)
      * wealth * CASE WHEN month(d) = 12 THEN 1.1 ELSE 1 END)::BIGINT amount_cents FROM (
    SELECT CASE WHEN credit IS NOT NULL AND r(k, 'cc') < 0.55 AND r(k, 'ty') < 0.96 THEN credit ELSE debit END account_id, debit, segment,
      d + to_hours(pick([0,7,8,8,9,10,11,12,12,13,13,14,15,16,17,17,18,18,19,19,20,21,22,23], k, 'hr')) + to_seconds((r(k, 'sec') * 3599)::BIGINT) txn_ts,
      CASE WHEN r(k, 'ty') < 0.96 THEN 'PURCHASE' ELSE 'ATM' END txn_type,
      CASE WHEN r(k, 'ty') >= 0.96 THEN 'ATM' WHEN r(k, 'ch') < (CASE WHEN age < 35 THEN 0.40 WHEN age < 65 THEN 0.31 ELSE 0.18 END) THEN 'ONLINE' WHEN r(k, 'ch') < 0.74 THEN 'TAP' ELSE 'CHIP' END channel,
      CASE WHEN r(k, 'ty') >= 0.96 THEN 'CASH'
           WHEN month(d) IN (11, 12) AND r(k, 'gift') < 0.22 THEN pick(['ELECTRONICS','CLOTHING','GIFTS','GIFTS'], k, 'mc')
           WHEN month(d) IN (6, 7, 8) AND r(k, 'gift') < 0.06 THEN 'TRAVEL'
           ELSE pick(['GROCERY','GROCERY','GROCERY','GROCERY','GROCERY','DINING','DINING','DINING','DINING','GAS','GAS','GAS','TRANSPORT','TRANSPORT','CLOTHING','HEALTH','HEALTH','UTILITIES','ELECTRONICS','TRAVEL'], k, 'mc') END merchant_category,
      CASE WHEN r(k, 'ss') < 0.965 THEN 'SETTLED' WHEN r(k, 'ss') < 0.993 THEN 'DECLINED' ELSE 'REVERSED' END status, wealth, d, k
    FROM (SELECT *, hash(debit, g) k FROM spenders, LATERAL (SELECT unnest(range(n)) g)) t
    JOIN slots ON slot_key = 'card' || slot_of(k, 'ts') WHERE d BETWEEN start_on AND stop_on);
-- Rule R-117 went live on 14 September 2026. It declines large online purchases by the bank's best customers, nearly all genuine.
CREATE TABLE wrongly_declined AS SELECT k, debit, txn_ts FROM raw_txns WHERE txn_ts >= DATE '2026-09-14' AND channel = 'ONLINE' AND amount_cents >= 15000 AND segment <> 'MASS' AND r(k, 'r117') < 0.3;
-- Many of them then put the card away.
CREATE TABLE quitters AS SELECT debit, min(txn_ts) + INTERVAL 2 DAY quit_at FROM wrongly_declined GROUP BY 1 HAVING r(debit, 'quit') < 0.28;
CREATE TABLE card_transactions AS SELECT 9000000000 + row_number() OVER (ORDER BY txn_ts, k) txn_id, * EXCLUDE (k) FROM (
  SELECT account_id, t.txn_ts, txn_type, 'CUSTOMER' initiated_by, channel, merchant_category, CASE WHEN w.k IS NOT NULL THEN 'DECLINED' ELSE t.status END status,
    CASE WHEN w.k IS NOT NULL THEN 'SUSPECTED_FRAUD' WHEN t.status = 'DECLINED' THEN CASE WHEN r(t.k, 'dr') < 0.68 THEN 'INSUFFICIENT_FUNDS' WHEN r(t.k, 'dr') < 0.88 THEN 'WRONG_DETAILS' ELSE 'SUSPECTED_FRAUD' END END decline_reason,
    CASE WHEN w.k IS NOT NULL THEN 'R-117' WHEN t.status = 'DECLINED' AND r(t.k, 'dr') >= 0.88 THEN pick(['R-021','R-042','R-063'], t.k, 'rule') END rule_id,
    CASE WHEN w.k IS NOT NULL OR (t.status = 'DECLINED' AND r(t.k, 'dr') >= 0.88) THEN 'CLEARED' ELSE 'NONE' END fraud_status, amount_cents, NULL::BIGINT case_id, t.k
  FROM raw_txns t LEFT JOIN wrongly_declined w USING (k) LEFT JOIN quitters q ON q.debit = t.debit WHERE quit_at IS NULL OR t.txn_ts < quit_at
  UNION ALL
  SELECT account_id, m + INTERVAL 1 MONTH - INTERVAL 1 HOUR, CASE WHEN r(account_id, 'fi') < 0.5 THEN 'FEE' ELSE 'INTEREST' END, 'BANK', 'SYSTEM', 'BANK',
    'SETTLED', NULL, NULL, 'NONE', (300 + r(hash(account_id, m), 'fa') * 2700)::BIGINT, NULL, hash(account_id, m, 'fee')
  FROM accounts, generate_series(TIMESTAMP '2025-07-01', date_trunc('month', as_of_date()) - INTERVAL 1 MONTH, INTERVAL 1 MONTH) t(m)
  WHERE closed_on IS NULL AND r(account_id, 'fee') < 0.28
  -- Fraud that got through: one posting for each card case.
  UNION ALL
  SELECT account_id, loss_date + to_minutes((r(case_id, 'tm') * 1439)::BIGINT), 'PURCHASE', 'CUSTOMER', 'ONLINE', pick(['ELECTRONICS','ELECTRONICS','GIFTS','CLOTHING','TRAVEL'], case_id, 'mc'), 'SETTLED', NULL, NULL,
    CASE status WHEN 'CONFIRMED' THEN 'CONFIRMED' WHEN 'OPEN' THEN 'UNDER_REVIEW' ELSE 'CLEARED' END, gross_loss_cents, case_id, hash(case_id, 'card')
  FROM cases_base JOIN checking USING (customer_id) WHERE typology IN ('CARD_NOT_PRESENT', 'FIRST_PARTY')
  -- Fraud that was stopped, about two dollars for each one that got through.
  UNION ALL
  SELECT account_id, d + to_minutes((r(k, 'tm') * 1439)::BIGINT), 'PURCHASE', 'CUSTOMER', 'ONLINE', pick(['ELECTRONICS','ELECTRONICS','GIFTS','CLOTHING','TRAVEL'], k, 'mc'), 'DECLINED', 'SUSPECTED_FRAUD',
    CASE WHEN d >= DATE '2026-09-14' AND segment <> 'MASS' AND (1800 - ln(1 - r(k, 'am')) * 24000)::BIGINT >= 15000 AND r(k, 'ru') < 0.8 THEN 'R-117' ELSE pick(['R-021','R-042','R-042','R-063'], k, 'rule') END, 'CONFIRMED', (1800 - ln(1 - r(k, 'am')) * 24000)::BIGINT, NULL, k
  FROM (SELECT account_id, segment, hash(account_id, g, 'stopped') k FROM checking, range(2) t(g) WHERE r(hash(account_id, g), 'att') < 0.018) JOIN slots ON slot_key = 'card_fraud' || slot_of(k, 'ts'));
DROP TABLE raw_txns;
CREATE TABLE rules AS SELECT * FROM (VALUES
  ('R-021', 'Many purchases in minutes', DATE '2024-03-04', 'Declines the sixth online purchase within ten minutes.'),
  ('R-042', 'New device, high value', DATE '2024-09-16', 'Declines purchases over $300 from a device not seen before.'),
  ('R-063', 'Unusual delivery address', DATE '2025-05-12', 'Declines online orders sent to an address linked to earlier fraud.'),
  ('R-117', 'Large online purchase', DATE '2026-09-14', 'Declines online purchases of $150 or more on Affluent and Premier accounts when the score is above 0.4.')) v(rule_id, rule_name, live_from, description);
CREATE TABLE alerts AS SELECT 600000000 + row_number() OVER (ORDER BY txn_id) alert_id, txn_id, txn_ts + INTERVAL 2 SECOND created_at,
    round(CASE WHEN fraud_status = 'CONFIRMED' THEN 0.7 + 0.3 * r(txn_id, 'as') ELSE 0.4 + 0.5 * r(txn_id, 'as') END, 3) score,
    CASE fraud_status WHEN 'CONFIRMED' THEN 'ESCALATED' WHEN 'UNDER_REVIEW' THEN 'PENDING' ELSE 'FALSE_POSITIVE' END disposition
  FROM card_transactions WHERE initiated_by = 'CUSTOMER' AND (rule_id IS NOT NULL OR case_id IS NOT NULL OR r(txn_id, 'al') < 0.002);
""")

# Transfers: pay coming in, payments going out, about 4% of them abroad.
db.execute("""
CREATE TABLE country_risk AS SELECT * FROM (VALUES ('United States','STANDARD'),('Mexico','STANDARD'),('India','STANDARD'),('Canada','STANDARD'),('Philippines','STANDARD'),('United Kingdom','STANDARD'),
  ('Dominican Republic','STANDARD'),('Guatemala','STANDARD'),('China','STANDARD'),('Vietnam','STANDARD'),('Germany','STANDARD'),('Brazil','STANDARD'),('Norvania','HIGH'),('Kessaria','HIGH'),('Port Maren','HIGH')) v(country, risk_rating);
CREATE MACRO abroad(id) AS CASE WHEN r(id, 'hr') < 0.012 THEN pick(['Norvania','Kessaria','Port Maren'], id, 'hc') ELSE
  pick(['Mexico','Mexico','Mexico','Mexico','Mexico','India','India','India','Canada','Canada','Philippines','Philippines','United Kingdom','United Kingdom','Dominican Republic','Guatemala','China','Vietnam','Germany','Brazil'], id, 'co') END;
CREATE MACRO ext(id) AS 'EXT-' || lpad((hash(id, 'ext') % 10000000000)::VARCHAR, 10, '0');
CREATE MACRO device(id) AS 'DEV-' || lpad(to_hex(hash(id, 'device') % 4294967296), 8, '0');
CREATE TABLE numbered AS SELECT account_id, row_number() OVER (ORDER BY account_id) - 1 i FROM checking;
SET VARIABLE n_accounts = (SELECT count(*) FROM numbered);
CREATE MACRO other_accounts() AS getvariable('n_accounts');
CREATE TABLE raw_transfers AS
  SELECT account_id, d + to_minutes((420 + r(k, 'tm') * 900)::BIGINT) transfer_ts, type AS transfer_type, dir direction,
    CASE WHEN dir = 'OUT' THEN 'LFG-' || account_id WHEN type = 'CASH_DEPOSIT' THEN 'CASH' ELSE ext(hash(account_id, 'employer')) END source_account, CASE WHEN dir = 'IN' AND intl THEN abroad(k) ELSE 'United States' END source_country,
    CASE WHEN dir = 'IN' THEN 'LFG-' || account_id WHEN inside THEN 'LFG-' || other ELSE ext(hash(account_id, (r(k, 'pal') * 5)::INT)) END destination_account, CASE WHEN dir = 'OUT' AND intl THEN abroad(k) ELSE 'United States' END destination_country,
    (CASE WHEN type = 'CASH_DEPOSIT' THEN least(2000 - ln(1 - r(k, 'am')) * 45000, 600000) WHEN dir = 'IN' THEN 70000 + r(account_id, 'pay') * 330000 + r(k, 'am') * 9000 WHEN type = 'WIRE' THEN 200000 - ln(1 - r(k, 'am')) * 900000 WHEN intl THEN 5000 - ln(1 - r(k, 'am')) * 33000 ELSE 1000 - ln(1 - r(k, 'am')) * 26000 END)::BIGINT amount_cents,
    CASE WHEN type <> 'CASH_DEPOSIT' AND r(k, 'st') < 0.004 THEN 'BLOCKED' WHEN r(k, 'st') < 0.010 THEN 'RETURNED' ELSE 'COMPLETED' END status,
    CASE WHEN type <> 'CASH_DEPOSIT' AND r(k, 'st') < 0.004 THEN 'CLEARED' ELSE 'NONE' END fraud_status, CASE WHEN dir = 'OUT' THEN device(hash(customer_id, r(k, 'dv') < 0.12)) END device_id, NULL::BIGINT case_id, k
  FROM (SELECT t.*, o.account_id other, CASE WHEN dir = 'IN' THEN CASE WHEN r(k, 'ty') < 0.1 THEN 'CASH_DEPOSIT' ELSE 'ACH' END WHEN r(k, 'ty') < 0.55 THEN 'INSTANT' WHEN r(k, 'ty') < 0.97 THEN 'ACH' ELSE 'WIRE' END AS type,
        r(k, 'intl') < CASE WHEN dir = 'IN' THEN 0.0 ELSE 0.055 END intl, r(k, 'in') < 0.2 AND r(k, 'intl') >= 0.055 inside
    FROM (SELECT customer_id, account_id, opened_on, hash(account_id, g, 'xfer') k, CASE WHEN r(hash(account_id, g, 'xfer'), 'dir') < 0.42 THEN 'IN' ELSE 'OUT' END dir
      FROM checking, LATERAL (SELECT unnest(range((r(account_id, 'xn') * 30)::INT)) g) WHERE r(account_id, 'usesxfer') < 0.75) t
    JOIN numbered o ON o.i = (hash(k, 'to') % other_accounts())::BIGINT)
  JOIN slots ON slot_key = (CASE WHEN dir = 'IN' THEN 'payday' ELSE 'transfer' END) || slot_of(k, 'ts') WHERE d >= opened_on;
-- Money lost to scams and takeovers leaves the victim's account. Three in four August scams pay into the ring.
CREATE TABLE fraud_transfers AS SELECT c.*, account_id, loss_date + to_minutes((540 + r(case_id, 'tm') * 480)::BIGINT) ts,
    CASE WHEN typology = 'PAYMENT_SCAM' AND loss_date BETWEEN DATE '2026-08-03' AND DATE '2026-08-30' AND r(case_id, 'toring') < 0.75 THEN 2 + (hash(case_id, 'which') % 23)::BIGINT END ring_n
  FROM cases_base c JOIN checking USING (customer_id, party_id) WHERE typology IN ('PAYMENT_SCAM', 'ACCOUNT_TAKEOVER');
INSERT INTO raw_transfers SELECT f.account_id, ts, 'INSTANT', 'OUT', 'LFG-' || f.account_id, 'United States', CASE WHEN ring_n IS NULL THEN ext(case_id) ELSE 'LFG-' || ring.account_id END,
    CASE WHEN ring_n IS NULL AND r(case_id, 'for') < 0.2 THEN abroad(case_id) ELSE 'United States' END, gross_loss_cents, 'COMPLETED',
    CASE f.status WHEN 'CONFIRMED' THEN 'CONFIRMED' WHEN 'OPEN' THEN 'UNDER_REVIEW' ELSE 'CLEARED' END, CASE WHEN typology = 'ACCOUNT_TAKEOVER' THEN device(hash(case_id, 'thief')) ELSE device(hash(f.customer_id, false)) END, case_id, hash(case_id, 'ft')
  FROM fraud_transfers f LEFT JOIN ring ON n = ring_n;
-- Within hours the ring passes it to the collector, who wires it abroad each evening.
INSERT INTO raw_transfers SELECT m.account_id, ts + to_minutes((45 + r(case_id, 'hop') * 260)::BIGINT), 'INSTANT', 'OUT', 'LFG-' || m.account_id, 'United States', 'LFG-' || c.account_id, 'United States',
    (gross_loss_cents * 0.93)::BIGINT, 'COMPLETED', 'UNDER_REVIEW', device('ring' || (m.n % 3)), NULL, hash(case_id, 'hop') FROM fraud_transfers f JOIN ring m ON m.n = ring_n, (SELECT account_id FROM ring WHERE n = 1) c;
INSERT INTO raw_transfers SELECT c.account_id, loss_date + INTERVAL 22 HOUR, 'WIRE', 'OUT', 'LFG-' || c.account_id, 'United States', 'EXT-4471900' || (100 + dayofyear(loss_date) % 2), 'Norvania',
    (sum(gross_loss_cents) * 0.93 * 0.97)::BIGINT, 'COMPLETED', 'UNDER_REVIEW', device('ring1'), NULL, hash(loss_date, 'wire') FROM fraud_transfers, (SELECT account_id FROM ring WHERE n = 1) c WHERE ring_n IS NOT NULL GROUP BY c.account_id, loss_date;
-- Mule accounts outside the ring receive money from outside.
INSERT INTO raw_transfers SELECT account_id, loss_date + to_minutes((600 + r(case_id, 'tm') * 400)::BIGINT), 'INSTANT', 'IN', ext(hash(case_id, 'victim')), 'United States', 'LFG-' || account_id, 'United States', gross_loss_cents, 'COMPLETED',
    CASE status WHEN 'CONFIRMED' THEN 'CONFIRMED' WHEN 'OPEN' THEN 'UNDER_REVIEW' ELSE 'CLEARED' END, NULL, case_id, hash(case_id, 'mule') FROM cases_base JOIN checking USING (customer_id, party_id) WHERE typology = 'MULE_ACCOUNT';
-- Fraudulent transfers that were stopped.
INSERT INTO raw_transfers SELECT account_id, d + to_minutes((540 + r(k, 'tm') * 480)::BIGINT), 'INSTANT', 'OUT', 'LFG-' || account_id, 'United States', ext(k), CASE WHEN r(k, 'for') < 0.3 THEN abroad(k) ELSE 'United States' END,
    (15000 - ln(1 - r(k, 'am')) * 170000)::BIGINT, 'BLOCKED', 'CONFIRMED', device(hash(k, 'thief')), NULL, k FROM (SELECT account_id, hash(account_id, 'stopx') k FROM checking WHERE r(account_id, 'stopx') < 0.0075) JOIN slots ON slot_key = 'flat' || slot_of(k, 'ts');
-- 70 accounts make repeated cash deposits just under $10,000.
INSERT INTO raw_transfers SELECT account_id, DATE '2026-01-10' + (r(account_id, 'sd') * 310)::INT + (g * 2)::INT + to_minutes((600 + r(hash(account_id, g), 'm') * 300)::BIGINT), 'CASH_DEPOSIT', 'IN', 'CASH', 'United States', 'LFG-' || account_id, 'United States',
    (900000 + r(hash(account_id, g), 'a') * 95000)::BIGINT, 'COMPLETED', 'NONE', NULL, NULL, hash(account_id, g, 'structuring') FROM (SELECT account_id FROM checking ORDER BY hash(account_id, 'struct') LIMIT 70), range(5) t(g);
CREATE TABLE transfers AS SELECT 5000000000 + row_number() OVER (ORDER BY transfer_ts, k) transfer_id, * EXCLUDE (k) FROM raw_transfers;
DROP TABLE raw_transfers;
CREATE TABLE aml_alerts AS SELECT 650000000 + row_number() OVER (ORDER BY transfer_id, scenario) alert_id, * FROM (
  SELECT transfer_id, t.account_id, 'HIGH_RISK_COUNTRY' scenario, transfer_ts + INTERVAL 10 MINUTE created_at,
    CASE WHEN ring.n = 1 THEN CASE WHEN transfer_ts < DATE '2026-08-10' THEN 'FALSE_POSITIVE' WHEN transfer_ts < DATE '2026-08-24' THEN 'PENDING' ELSE 'ESCALATED' END WHEN r(transfer_id, 'ad') < 0.91 THEN 'FALSE_POSITIVE' WHEN r(transfer_id, 'ad') < 0.96 THEN 'PENDING' ELSE 'ESCALATED' END disposition,
    CASE WHEN ring.n = 1 THEN CASE WHEN transfer_ts < DATE '2026-08-10' THEN 'Customer said the wire was for family. Closed without checking where the money came from.' WHEN transfer_ts < DATE '2026-08-24' THEN 'Third alert on this account in two weeks. In the queue for review.' ELSE 'Incoming money matches reported scam payments. Account restricted.' END
      ELSE pick(['Regular payment to family, same recipient for over a year.','Recipient and purpose checked with the customer.','Fits the customer''s income and history.','Waiting for documents from the customer.'], transfer_id, 'note') END analyst_notes
  FROM transfers t LEFT JOIN ring USING (account_id) JOIN country_risk c ON c.country = CASE direction WHEN 'OUT' THEN destination_country ELSE source_country END WHERE risk_rating = 'HIGH'
  UNION ALL SELECT transfer_id, t.account_id, 'RAPID_MOVEMENT', transfer_ts + INTERVAL 10 MINUTE, CASE WHEN transfer_ts < DATE '2026-08-16' THEN 'FALSE_POSITIVE' ELSE 'ESCALATED' END,
    CASE WHEN transfer_ts < DATE '2026-08-16' THEN 'Amount under the review limit. Closed.' ELSE 'Money in and out within hours. Same device as other accounts under review.' END
  FROM transfers t JOIN ring USING (account_id) WHERE ring.n > 1 AND fraud_status = 'UNDER_REVIEW' AND direction = 'OUT' AND r(transfer_id, 'rm') < 0.3
  UNION ALL SELECT transfer_id, account_id, 'RAPID_MOVEMENT', transfer_ts + INTERVAL 10 MINUTE, CASE WHEN r(transfer_id, 'ad') < 0.95 THEN 'FALSE_POSITIVE' ELSE 'ESCALATED' END, pick(['Paying rent after payday.','Moving savings to another bank.','Fits the customer''s history.'], transfer_id, 'note')
  FROM transfers WHERE direction = 'OUT' AND amount_cents > 100000 AND r(transfer_id, 'rm2') < 0.008
  UNION ALL SELECT transfer_id, account_id, 'STRUCTURING', transfer_ts + INTERVAL 1 DAY, CASE WHEN r(account_id, 'sx') < 0.45 THEN 'ESCALATED' WHEN r(account_id, 'sx') < 0.7 THEN 'PENDING' ELSE 'FALSE_POSITIVE' END, pick(['Several cash deposits just under $10,000 within days.','Customer says it is takings from a small shop. Asked for records.'], account_id, 'note')
  FROM (SELECT *, row_number() OVER (PARTITION BY account_id ORDER BY transfer_ts) i FROM transfers WHERE transfer_type = 'CASH_DEPOSIT' AND amount_cents BETWEEN 900000 AND 999999) WHERE i = 3);
CREATE TABLE cases_linked AS SELECT c.* EXCLUDE (party_id), coalesce(t.account_id, x.account_id) account_id, CASE WHEN t.txn_id IS NOT NULL THEN 'CARD' WHEN x.transfer_id IS NOT NULL THEN 'TRANSFER' END evidence_type, coalesce(t.txn_id, x.transfer_id) evidence_id,
    CASE WHEN x.direction = 'OUT' THEN x.destination_account END paid_to, ring.n ring_n
  FROM cases_base c LEFT JOIN card_transactions t USING (case_id) LEFT JOIN transfers x USING (case_id) LEFT JOIN ring ON ring.customer_id = c.customer_id;
""")

db.execute("""
-- Installment loans are written off after 120 days. Loans written in late 2023 went bad about three times as often.
CREATE TABLE loans AS SELECT 700000000 + row_number() OVER (ORDER BY hash(customer_id, 'loan')) loan_id, customer_id,
    CASE WHEN auto THEN 'AUTO' ELSE 'PERSONAL' END product, originated_on, principal_cents, (principal_cents * (0.15 + 0.8 * r(customer_id, 'out')))::BIGINT outstanding_cents, dpd::INTEGER days_past_due,
    CASE WHEN dpd > 120 THEN 'CHARGED_OFF' WHEN dpd >= 100 AND r(customer_id, 'df') < 0.5 THEN 'DEFAULT' WHEN dpd > 0 THEN 'LATE' ELSE 'CURRENT' END status
  FROM (SELECT customer_id, originated_on, auto, (CASE WHEN auto THEN 900000 + r(customer_id, 'pr') * 4600000 ELSE 200000 + r(customer_id, 'pr') * 2300000 END)::BIGINT principal_cents,
      CASE WHEN dq < 0.93 THEN 0 WHEN dq < 0.96 THEN 1 + (r(customer_id, 'd1') * 28)::INT WHEN dq < 0.975 THEN 30 + (r(customer_id, 'd2') * 59)::INT
           WHEN dq < 0.988 THEN 90 + (r(customer_id, 'd3') * 30)::INT ELSE 121 + (r(customer_id, 'd3') * 240)::INT END dpd
    FROM (SELECT *, CASE WHEN originated_on BETWEEN DATE '2023-07-01' AND DATE '2023-12-31' THEN 1 - (1 - r(customer_id, 'dq')) / 3 ELSE r(customer_id, 'dq') END dq
      FROM (SELECT *, DATE '2022-06-01' + (r(customer_id, 'lo') * 1600)::INT originated_on, r(customer_id, 'lp') < 0.45 auto FROM customers WHERE status <> 'CLOSED') WHERE r(customer_id, 'hasloan') < 0.21));
""")

# Simulated weather drives the claims. The events are invented.
db.execute("""
CREATE TABLE weather_events AS SELECT * FROM (VALUES
  ('January winter storm', DATE '2026-01-12', DATE '2026-01-14', ['New York','Boston','Philadelphia','Washington','Chicago','Columbus','Minneapolis'], 'SNOW'),
  ('February deep freeze', DATE '2026-02-02', DATE '2026-02-07', ['Dallas','Houston','St. Louis','Kansas City','Nashville','New Orleans'], 'COLD'),
  ('May hailstorm', DATE '2026-05-19', DATE '2026-05-20', ['Dallas','Denver','Kansas City'], 'HAIL'),
  ('September hurricane', DATE '2026-09-10', DATE '2026-09-12', ['Tampa','Miami'], 'HURRICANE')) v(event_name, a, b, areas, kind);
CREATE TABLE weather_daily AS SELECT d weather_date, city, state, event_name, kind,
    round(low - swing * cos(2 * pi() * (dayofyear(d) - 22) / 365) + (r(hash(d, state), 't') - 0.5) * 16 + CASE kind WHEN 'COLD' THEN -26 WHEN 'SNOW' THEN -14 ELSE 0 END, 1) low_temp_f,
    round(CASE kind WHEN 'HURRICANE' THEN 5 + 4 * r(hash(d, city), 'rx') WHEN 'HAIL' THEN 1.6 ELSE least(CASE WHEN r(hash(d, state), 'wet') < CASE WHEN city IN ('Los Angeles','Phoenix') THEN 0.08 ELSE 0.3 END THEN -ln(1 - r(hash(d, city), 'rn')) * 0.4 ELSE 0 END, 2.8) END, 2) rainfall_in,
    round(CASE kind WHEN 'HURRICANE' THEN 92 + 25 * r(hash(d, city), 'gx') WHEN 'SNOW' THEN 48 + 10 * r(hash(d, city), 'gx') ELSE least(13 - ln(1 - r(hash(d, state), 'g')) * 7, 46) END, 1) max_gust_mph
  FROM calendar CROSS JOIN cities LEFT JOIN weather_events ON d BETWEEN a AND b AND list_contains(areas, city);
CREATE TABLE terms AS SELECT policyholder_id, party_id, city, (as_of_date() - date_of_birth) / 365.25 age, p product, d start_date
    FROM (SELECT h.*, p FROM policyholders h CROSS JOIN (VALUES ('AUTO', 0.72), ('HOME', 0.42), ('RENTERS', 0.2)) v(p, share) WHERE r(policyholder_id, p) < share)
    JOIN slots ON slot_key = p || slot_of(policyholder_id, p || 's');
INSERT INTO terms SELECT policyholder_id, party_id, city, age, product, (start_date + INTERVAL 1 YEAR)::DATE FROM terms
  WHERE start_date + INTERVAL 1 YEAR <= as_of_date() AND r(policyholder_id, product || 'renew') < 0.82;
CREATE TABLE policies AS SELECT 300000000 + row_number() OVER (ORDER BY hash(policyholder_id, product, start_date)) policy_id, policyholder_id, party_id, city, age, product, start_date,
    (start_date + INTERVAL 1 YEAR - INTERVAL 1 DAY)::DATE end_date, CASE WHEN r(k, 'can') < 0.08 AND start_date + c <= as_of_date() THEN start_date + c END cancelled_on,
    (CASE product WHEN 'AUTO' THEN (95000 + r(k, 'pm') * 130000) * CASE WHEN age < 25 THEN 1.9 ELSE 1 END
      WHEN 'HOME' THEN (110000 + r(k, 'pm') * 140000) * CASE WHEN city IN ('Miami','Tampa','New Orleans') THEN 2.1 WHEN city IN ('Dallas','Houston','Denver') THEN 1.4 ELSE 1 END ELSE 12000 + r(k, 'pm') * 14000 END)::BIGINT annual_premium_cents
  FROM (SELECT *, hash(policyholder_id, product, start_date) k, 15 + (r(hash(policyholder_id, product, start_date), 'cd') * 300)::INT c FROM terms);
CREATE TABLE claims_base AS SELECT 400000000 + row_number() OVER (ORDER BY hash(policy_id, 'claim')) claim_id, policy_id, product, city, event_name, low_temp_f, suspect, cause, loss_date, reported_date, status,
    CASE status WHEN 'SETTLED' THEN cost WHEN 'OPEN' THEN (cost * 0.4 * r(policy_id, 'pp'))::BIGINT ELSE 0 END paid_cents,
    -- Adjusters do not clear the estimate when a claim is withdrawn.
    CASE status WHEN 'SETTLED' THEN 0 WHEN 'OPEN' THEN cost - (cost * 0.4 * r(policy_id, 'pp'))::BIGINT ELSE cost END case_reserve_cents
  FROM (SELECT *, least(loss_date + (-ln(1 - r(policy_id, 'rl')) * 6)::INT, as_of_date()) reported_date,
      CASE WHEN r(policy_id, 'ws') < 0.07 THEN 'WITHDRAWN' WHEN loss_date >= as_of_date() - 90 AND r(policy_id, 'os') < 0.75 THEN 'OPEN' WHEN r(policy_id, 'os') < 0.16 THEN 'OPEN' ELSE 'SETTLED' END status,
      (CASE cause WHEN 'COLLISION' THEN 150000 - ln(1 - u) * 860000 WHEN 'GLASS' THEN 25000 + u * 70000 WHEN 'VANDALISM' THEN 40000 - ln(1 - u) * 140000 WHEN 'HAIL' THEN 180000 - ln(1 - u) * 480000
         WHEN 'WIND' THEN 300000 - ln(1 - u) * 1500000 WHEN 'FLOOD' THEN 800000 - ln(1 - u) * 3200000 WHEN 'BURST_PIPE' THEN 250000 - ln(1 - u) * 1100000 WHEN 'FIRE' THEN 800000 - ln(1 - u) * 6500000
         WHEN 'WATER_LEAK' THEN 180000 - ln(1 - u) * 850000 WHEN 'THEFT' THEN (CASE product WHEN 'AUTO' THEN 400000 - ln(1 - u) * 900000 WHEN 'HOME' THEN 100000 - ln(1 - u) * 380000 ELSE 40000 - ln(1 - u) * 150000 END)
         ELSE 30000 - ln(1 - u) * 120000 END)::BIGINT cost
    FROM (SELECT *, r(policy_id, 'cost') u, CASE
          WHEN product = 'AUTO' THEN CASE WHEN kind = 'HAIL' AND NOT suspect THEN 'HAIL' WHEN suspect OR (low_temp_f <= 30 AND r(policy_id, 'ice') < 0.5) THEN 'COLLISION' ELSE pick(['COLLISION','COLLISION','COLLISION','COLLISION','COLLISION','GLASS','GLASS','GLASS','THEFT','VANDALISM'], policy_id, 'cause') END
          WHEN product = 'HOME' THEN CASE WHEN kind = 'HAIL' THEN 'HAIL' WHEN kind = 'HURRICANE' THEN pick(['WIND','WIND','FLOOD'], policy_id, 'cause') WHEN kind IN ('COLD', 'SNOW') OR low_temp_f <= 5 THEN 'BURST_PIPE'
            ELSE pick(['WATER_LEAK','WATER_LEAK','WATER_LEAK','WIND','WIND','THEFT','THEFT','ACCIDENTAL_DAMAGE','FIRE'], policy_id, 'cause') END
          ELSE pick(['THEFT','THEFT','ACCIDENTAL_DAMAGE','WATER_LEAK'], policy_id, 'cause') END cause
      FROM (SELECT p.*, start_date + (CASE WHEN s.party_id IS NOT NULL AND r(policy_id, 'early') < 0.5 THEN 3 + r(policy_id, 'ldt') * 42 -- suspects claim early
          ELSE r(policy_id, 'ldt') * 364 END)::INT loss_date, s.party_id IS NOT NULL suspect FROM policies p
        LEFT JOIN (SELECT DISTINCT party_id FROM cases_base WHERE customer_role <> 'VIC') s USING (party_id)
        WHERE r(policy_id, 'hasclaim') < CASE product WHEN 'AUTO' THEN 0.42 * CASE WHEN age < 25 THEN 1.8 ELSE 1 END WHEN 'HOME' THEN 0.50 ELSE 0.10 END * CASE WHEN s.party_id IS NULL THEN 1 ELSE 1.1 END) c
      JOIN weather_daily w ON w.city = c.city AND w.weather_date = c.loss_date
      WHERE (suspect OR r(policy_id, 'season') < CASE product
          WHEN 'AUTO' THEN CASE kind WHEN 'HAIL' THEN 1.0 WHEN 'SNOW' THEN 0.95 ELSE 0.33 + CASE WHEN low_temp_f <= 30 THEN 0.3 ELSE 0 END + CASE WHEN rainfall_in >= 0.5 THEN 0.15 ELSE 0 END END
          WHEN 'HOME' THEN CASE WHEN kind IS NOT NULL THEN 1.0 WHEN low_temp_f <= 5 THEN 0.3 ELSE 0.072 END
          ELSE 0.3 END) AND loss_date <= coalesce(cancelled_on - 1, as_of_date())));
""")

# Support: fraud victims report it, late borrowers ask for help, and the October app outage floods the queue.
db.execute("""
CREATE TABLE support_base AS SELECT 100000000 + row_number() OVER (ORDER BY opened_at, customer_id, topic) case_id, *, CASE WHEN status = 'RESOLVED' THEN resolve_at END resolved_at FROM (
  SELECT customer_id, topic, channel, priority, opened_at, first_reply_at, first_reply_at + to_minutes((20 - ln(1 - r(k, 'rs')) * 1500)::BIGINT) resolve_at,
    CASE WHEN first_reply_at + to_minutes((20 - ln(1 - r(k, 'rs')) * 1500)::BIGINT) > as_of_date() + INTERVAL 1 DAY OR r(k, 'stuck') < 0.015 THEN 'OPEN' ELSE 'RESOLVED' END status, k
  FROM (SELECT *, opened_at + to_minutes((2 - ln(1 - r(k, 'fr')) * CASE priority WHEN 'HIGH' THEN 28 WHEN 'MEDIUM' THEN 210 ELSE 600 END * CASE WHEN outage THEN 5 ELSE 1 END)::BIGINT) first_reply_at
    FROM (SELECT customer_id, topic, k, d IN (DATE '2026-10-06', DATE '2026-10-07') AND topic = 'APP_LOGIN' outage, pick(['PHONE','PHONE','PHONE','CHAT','CHAT','CHAT','EMAIL','EMAIL','BRANCH'], k, 'ch') channel,
        CASE WHEN topic IN ('FRAUD_REPORT', 'CARD_LOST') THEN 'HIGH' WHEN topic IN ('CARD_DISPUTE', 'TRANSFER_DELAY', 'APP_LOGIN', 'LOAN_HARDSHIP', 'CARD_DECLINED') THEN 'MEDIUM' ELSE 'LOW' END priority,
        least(d, as_of_date() - 1) + to_minutes((480 + r(k, 'hh') * 720)::BIGINT) opened_at
      FROM (SELECT customer_id, topic, k, d FROM (SELECT customer_id, topic, kind, hash(customer_id, topic) k FROM customers CROSS JOIN (VALUES ('CARD_DISPUTE', 0.030, 'weekday'), ('APP_LOGIN', 0.042, 'app'),
              ('FEE_QUESTION', 0.034, 'weekday'), ('TRANSFER_DELAY', 0.018, 'weekday'), ('CARD_LOST', 0.02, 'flat'), ('CARD_DECLINED', 0.008, 'weekday')) v(topic, share, kind) WHERE status <> 'CLOSED' AND r(customer_id, topic) < share)
            JOIN slots ON slot_key = kind || slot_of(k, 'day')
        UNION ALL SELECT customer_id, 'FRAUD_REPORT', hash(customer_id, 'fr'), opened_on FROM cases_base WHERE customer_role = 'VIC' AND r(customer_id, 'reports') < 0.85
        UNION ALL SELECT customer_id, 'CARD_DECLINED', hash(customer_id, 'cd'), min(txn_ts)::DATE FROM wrongly_declined w JOIN checking c ON c.account_id = w.debit GROUP BY 1 HAVING r(customer_id, 'cd') < 0.09
        UNION ALL SELECT customer_id, 'LOAN_HARDSHIP', hash(customer_id, 'lh'), d FROM loans JOIN slots ON slot_key = 'weekday' || slot_of(customer_id, 'lhd') WHERE days_past_due > 0 AND r(customer_id, 'lh') < 0.4))));
""")


def with_text(source, target, names, write):
    """Copy a table, adding text columns written from each row's own facts."""
    ids = names[0]
    rows = db.execute(f"SELECT * FROM {source}").to_arrow_table().to_pylist()
    out = [write(row) for row in rows]
    written = pa.table({ids: [row[ids] for row in rows], **{n: pa.array([o[i] for o in out], pa.string()) for i, n in enumerate(names[1:])}})
    db.register("written", written)
    db.execute(f"CREATE TABLE {target} AS SELECT * FROM {source} JOIN written USING ({ids})")
    db.unregister("written")


with_text("cases_linked", "cases", ["case_id", "narrative", "findings"], texts.fraud)
with_text("claims_base", "claims", ["claim_id", "adjuster_notes"], lambda row: (texts.claim(row),))
with_text("support_base", "support_cases", ["case_id", "customer_message", "agent_notes", "resolution"], texts.support)
db.execute("""ALTER TABLE support_cases ADD COLUMN satisfaction_score INTEGER;
UPDATE support_cases SET satisfaction_score = CASE WHEN date_diff('minute', opened_at, first_reply_at) > CASE priority WHEN 'HIGH' THEN 60 WHEN 'MEDIUM' THEN 480 ELSE 1440 END
  THEN pick([1,1,2,2,3,3,4], k, 'sat') ELSE pick([2,3,4,4,4,5,5,5,5], k, 'sat') END WHERE status = 'RESOLVED' AND r(k, 'answered') < 0.38""")

# Lifetime value: yearly contribution, kept 90% a year and discounted at 10%, over five years (factor 2.85).
db.execute("""
CREATE TABLE contribution AS SELECT party_id, (coalesce(card, 0) + coalesce(deposit, 0) + coalesce(loan, 0) + coalesce(cover, 0) - 4500)::BIGINT c FROM parties
  LEFT JOIN (SELECT party_id, sum(CASE WHEN initiated_by = 'CUSTOMER' THEN amount_cents * 0.012 ELSE amount_cents END) card FROM card_transactions JOIN accounts USING (account_id) JOIN customers USING (customer_id)
    WHERE card_transactions.status = 'SETTLED' AND txn_type <> 'ATM' AND txn_ts >= DATE '2025-12-01' AND txn_ts < DATE '2026-12-01' GROUP BY 1) USING (party_id)
  LEFT JOIN (SELECT party_id, sum(balance_cents * CASE product WHEN 'CREDIT_CARD' THEN 0.07 ELSE 0.021 END) deposit FROM accounts JOIN customers USING (customer_id) GROUP BY 1) USING (party_id)
  LEFT JOIN (SELECT party_id, sum(CASE WHEN days_past_due < 90 THEN outstanding_cents * 0.032 ELSE -outstanding_cents * 0.2 END) loan FROM loans JOIN customers USING (customer_id) GROUP BY 1) USING (party_id)
  LEFT JOIN (SELECT party_id, sum(annual_premium_cents * 0.09) cover FROM policies WHERE start_date <= DATE '2026-11-30' AND coalesce(cancelled_on - 1, end_date) >= DATE '2026-11-30' GROUP BY 1) USING (party_id);
CREATE TABLE customer_value AS SELECT party_id, m as_of_month, v model_version, (c * g)::BIGINT annual_contribution_cents,
    -- v2 ignored customers leaving and the time value of money, so it runs high. It still runs beside v3.
    (c * g * CASE v WHEN 'v2' THEN 5.0 ELSE 2.85 END)::BIGINT clv_5y_cents
  FROM contribution, (VALUES (DATE '2026-09-30', 'v2', 0.97), (DATE '2026-10-31', 'v2', 0.985), (DATE '2026-10-31', 'v3', 0.985), (DATE '2026-11-30', 'v2', 1.0), (DATE '2026-11-30', 'v3', 1.0)) t(m, v, g);
""")

order = {"card_transactions": "txn_ts", "transfers": "transfer_ts"}
for full_name in TABLES:
    name = {"financial_crime.aml.alerts": "aml_alerts"}.get(full_name, full_name.split(".")[-1])
    cols = ", ".join(f"{c}::{t} AS {c}" for c, t, _ in columns(full_name))
    folder = OUT / full_name
    folder.mkdir()
    if name in order:
        for m in range(18):
            month = f"DATE '2025-07-01' + INTERVAL {m} MONTH"
            db.execute(f"""COPY (SELECT {cols} FROM {name} WHERE {order[name]} >= {month} AND {order[name]} < {month} + INTERVAL 1 MONTH
                ORDER BY {order[name]}) TO '{folder}/part-{m:02d}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    else:
        db.execute(f"COPY (SELECT {cols} FROM {name} ORDER BY ALL) TO '{folder}/part-00.parquet' (FORMAT parquet, COMPRESSION zstd)")
    rows = db.execute(f"SELECT count(*) FROM '{folder}/*.parquet'").fetchall()[0][0]
    made = db.execute(f"SELECT count(*) FROM {name}").fetchall()[0][0]
    assert rows == made, f"{full_name}: wrote {rows} of {made} rows"
    print(f"{full_name:42} {rows:>12,} rows {sum(f.stat().st_size for f in folder.iterdir()) / 1e6:8.1f} MB", flush=True)
db.close()
(OUT / "work.duckdb").unlink()
print(f"generated in {time.time() - started:.0f}s")
