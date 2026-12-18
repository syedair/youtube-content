+++
tables = ["insurance.claims.claims", "insurance.policy.policies"]
synonyms = ["claims handling", "case reserve"]
updated = 2026-05-06T00:00:00Z
+++

## Reserves

`case_reserve_cents` is the adjuster's estimate of what is still to pay. Adjusters do not clear it when a claim is withdrawn, so leave withdrawn claims out of every cost figure.

## Active policyholders

Insurance counts a policyholder as active while at least one policy is in force. That count covers insurance only.

## Severe weather

Claims follow the weather. Compare loss dates with `insurance.reference.weather_daily` for the policyholder's city before calling a rise unusual. Storm, hail and freeze claims arrive in the days after the event.

## Warning signs in an auto claim

Look closer when the crash happened soon after the policy started, when the repair shop is far from the crash, when one shop appears in many unrelated claims, or when the customer pushes for fast cash. Read the adjuster's notes: the shop's name appears only there. Warning signs are a reason to check, not proof.
