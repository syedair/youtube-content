+++
tables = ["retail_banking.service.support_cases"]
synonyms = ["call back", "unhappy customer", "low score"]
updated = 2026-12-01T00:00:00Z
+++

## Follow-up calls after a low score

Call the customer back within 2 business days when `satisfaction_score` is 1 or 2. Skip the call if the case is still OPEN, and finish the case first.

## Who makes the call

A team leader makes the call, never the agent who handled the case.
