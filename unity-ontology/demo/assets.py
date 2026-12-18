"""The other things Larkfield keeps in the catalog: its procedures as files, metric views and functions.

None of these defines a number we ask Claude about. Otherwise the test with and without the ontology wouldn't be fair."""
import json
from pathlib import Path

# Each document's home: the schema of the team that owns it.
PROCEDURES = {
    "group_shared.core": ["group/SOP-GF-001-sales-drop-review.md"],
    "retail_banking.core": ["retail-banking/POL-RB-002-customers-and-lending.md"],
    "retail_banking.service": ["retail-banking/SOP-RB-007-customer-support.md"],
    "insurance.claims": ["insurance/SOP-IN-004-claims-handling.md"],
    "financial_crime.fraud": ["financial-crime/POL-FC-003-card-fraud-rules.md", "financial-crime/SOP-FC-012-fraud-investigation.md"],
    "financial_crime.aml": ["financial-crime/SOP-FC-020-aml-alerts.md"],
}

# name: comment, source table, filter, dimensions, measures (name: expression, type, comment). Querying one needs Spark 4.2 or later.
METRIC_VIEWS = {
    "retail_banking.service.support_metrics": ("Support volumes and reply times", "retail_banking.service.support_cases", None,
        {"month": ("date_trunc('MONTH', opened_at)", "TIMESTAMP"), "topic": ("topic", "VARCHAR"), "priority": ("priority", "VARCHAR")},
        {"cases": ("count(1)", "BIGINT", "Support cases opened"),
         "on_time_reply_rate": ("avg(CASE WHEN first_reply_at <= opened_at + CASE priority WHEN 'HIGH' THEN INTERVAL 1 HOUR WHEN 'MEDIUM' THEN INTERVAL 8 HOUR ELSE INTERVAL 24 HOUR END THEN 1.0 ELSE 0.0 END)", "DOUBLE", "Share of cases that got a first reply on time"),
         "average_satisfaction": ("avg(satisfaction_score)", "DOUBLE", "Average score, 1 to 5")}),
    "insurance.claims.claim_metrics": ("How many claims, and how fast people report them", "insurance.claims.claims", "status <> 'WITHDRAWN'",
        {"month": ("date_trunc('MONTH', loss_date)", "TIMESTAMP"), "cause": ("cause", "VARCHAR")},
        {"claims": ("count(1)", "BIGINT", "Claims, without withdrawn ones"),
         "reported_within_a_week": ("avg(CASE WHEN reported_date <= loss_date + INTERVAL 7 DAY THEN 1.0 ELSE 0.0 END)", "DOUBLE", "Share of claims reported within 7 days of the loss")}),
    "financial_crime.aml.alert_metrics": ("Money laundering alerts and how they ended", "financial_crime.aml.alerts", None,
        {"month": ("date_trunc('MONTH', created_at)", "TIMESTAMP"), "scenario": ("scenario", "VARCHAR")},
        {"alerts": ("count(1)", "BIGINT", "Alerts raised"),
         "false_positive_share": ("avg(CASE WHEN disposition = 'FALSE_POSITIVE' THEN 1.0 WHEN disposition = 'ESCALATED' THEN 0.0 END)", "DOUBLE", "Share of reviewed alerts that were false positives")}),
}

_model = json.loads((Path(__file__).resolve().parent / "model/files/model.json").read_text())
_score = f"""import math
weights = {json.dumps(_model["weights"])}
values = {{
    "log_amount": math.log(amount + 1),
    "log_times_usual": math.log((amount + 1) / (usual_amount + 1)),
    "is_night": 1 if hour < 6 else 0,
    "payments_last_hour": payments_last_hour,
    "merchant_category=" + merchant_category: 1,
}}
total = {_model["intercept"]} + sum(weights.get(name, 0) * value for name, value in values.items())
return 1 / (1 + math.exp(-total))"""

# name: comment, parameters (name, type, comment), return type, Python body.
FUNCTIONS = {
    "retail_banking.service.reply_target_hours": ("Hours we have to send a first reply, from SOP-RB-007", [("priority", "VARCHAR", "HIGH, MEDIUM or LOW")], "INTEGER",
        'return {"HIGH": 1, "MEDIUM": 8, "LOW": 24}[priority]'),
    "insurance.claims.days_into_policy": ("Days from the start of the policy to the loss. A very early loss is a warning sign in SOP-IN-004",
        [("start_date", "DATE", "First day of cover"), ("loss_date", "DATE", "Date of the incident")], "INTEGER", "return (loss_date - start_date).days"),
    "financial_crime.aml.in_structuring_range": ("Whether a cash deposit is between $9,000 and $10,000. From SOP-FC-020, which looks for three or more in 14 days", [("amount_cents", "BIGINT", "Deposit in cents")], "BOOLEAN",
        "return 900_000 <= amount_cents < 1_000_000"),
    "financial_crime.fraud.score_card_payment": ("Scores one online card payment from 0 to 1 with the card_fraud_score model",
        [("amount", "DOUBLE", "Payment in dollars"), ("usual_amount", "DOUBLE", "The account's usual online payment in dollars"), ("hour", "INTEGER", "Hour of the day, 0 to 23"),
         ("payments_last_hour", "INTEGER", "Other online payments on the account in the last hour"), ("merchant_category", "VARCHAR", "Merchant category, such as ELECTRONICS")], "DOUBLE", _score),
}


def metric_view_yaml(name):
    """The YAML that Spark's CREATE VIEW ... WITH METRICS takes. Strings are quoted the JSON way, which YAML accepts."""
    _, source, where, dimensions, measures = METRIC_VIEWS[name]
    lines = ['version: "0.1"', f"source: {source}"] + ([f"filter: {json.dumps(where)}"] if where else []) + ["dimensions:"]
    for key, value in dimensions.items():
        lines += [f"  - name: {key}", f"    expr: {json.dumps(value[0])}"]
    lines.append("measures:")
    for key, value in measures.items():
        lines += [f"  - name: {key}", f"    expr: {json.dumps(value[0])}"]
    return "\n".join(lines) + "\n"
