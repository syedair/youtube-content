"""Train a small card fraud model on Larkfield's made-up payments. Run from the demo folder, after generate.py:
uv run --no-project --python 3.12 --with duckdb==2.0.1 --with scikit-learn python model/train.py

It scores one online card payment from what is known when the customer pays. It learns from payments before the cutoff
and is tested on the ones after it. The result is model.json, plain numbers that any tool can read."""
import json
from pathlib import Path

import duckdb
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
CUTOFF = "2026-10-01"
NUMBERS = ["log_amount", "log_times_usual", "is_night", "payments_last_hour"]
db = duckdb.connect(config={"threads": 2, "memory_limit": "3GB"})
# One account in five keeps training light, and keeps the real share of fraud.
rows = db.execute(f"""
WITH online AS (
  SELECT txn_id, account_id, txn_ts, merchant_category, amount_cents / 100.0 AS amount, fraud_status,
         count(*) OVER (PARTITION BY account_id ORDER BY txn_ts RANGE BETWEEN INTERVAL 1 HOUR PRECEDING AND CURRENT ROW) - 1 AS payments_last_hour
  FROM '{HERE.parent}/staging/retail_banking.cards.card_transactions/*.parquet'
  WHERE channel = 'ONLINE' AND txn_type = 'PURCHASE' AND account_id % 5 = 0),
usual AS (SELECT account_id, median(amount) AS usual FROM online WHERE txn_ts < DATE '{CUTOFF}' AND fraud_status = 'NONE' GROUP BY 1)
SELECT ln(amount + 1) AS log_amount, ln((amount + 1) / (coalesce(usual, (SELECT median(usual) FROM usual)) + 1)) AS log_times_usual,
       (hour(txn_ts) < 6)::INT AS is_night, payments_last_hour, merchant_category, (fraud_status = 'CONFIRMED')::INT AS fraud, txn_ts >= DATE '{CUTOFF}' AS held_out
FROM online LEFT JOIN usual USING (account_id) WHERE fraud_status <> 'UNDER_REVIEW' ORDER BY txn_id""").fetchnumpy()
categories = sorted(set(rows["merchant_category"].tolist()))
x = np.column_stack([rows[n].astype("float64") for n in NUMBERS] + [(rows["merchant_category"] == c).astype("float64") for c in categories])
y, test = rows["fraud"], rows["held_out"].astype(bool)
scaler = StandardScaler().fit(x[~test])
model = LogisticRegression(max_iter=1000, class_weight="balanced").fit(scaler.transform(x[~test]), y[~test])
score = model.decision_function(scaler.transform(x[test]))
top = np.argsort(-score, kind="stable")[: len(score) // 100]
metrics = {"tested_payments": int(test.sum()), "tested_frauds": int(y[test].sum()), "roc_auc": round(float(roc_auc_score(y[test], score)), 3),
           "fraud_found_in_top_1_percent": round(float(y[test][top].sum() / y[test].sum()), 3), "fraud_share_of_top_1_percent": round(float(y[test][top].mean()), 3)}
features = NUMBERS + [f"merchant_category={c}" for c in categories]
weights = model.coef_[0] / scaler.scale_
(HERE / "files/model.json").parent.mkdir(exist_ok=True)
(HERE / "files/model.json").write_text(json.dumps({
    "model": "card_fraud_score", "kind": "logistic regression", "trained_on": f"online card purchases before {CUTOFF}", "tested_on": f"online card purchases from {CUTOFF}",
    "intercept": round(float(model.intercept_[0] - (scaler.mean_ * weights).sum()), 6), "weights": {f: round(float(w), 6) for f, w in zip(features, weights)}, "metrics": metrics}, indent=2) + "\n")
print(len(y), "payments,", int(y.sum()), "frauds", metrics)
print(json.loads((HERE / "files/model.json").read_text())["weights"])
