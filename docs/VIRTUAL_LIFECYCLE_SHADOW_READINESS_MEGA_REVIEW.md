# Step r13.22-Mega — Virtual Lifecycle Outcome + Stability + Shadow Readiness Gate

## Purpose

This mega-step combines the pre-PaperBroker review layers that are still at the same risk level:

- Virtual lifecycle outcome review
- Rule/state/symbol/timeframe stability review
- Exit quality proxy review
- Shadow readiness gate

It does not activate PaperBroker and does not create orders.

## Inputs

- `memory/rule_outcome_attribution_review/candidate_outcome_attribution_records.csv`
- `memory/rule_outcome_attribution_review/rule_outcome_attribution_review_report.json`

## Outputs

- `virtual_lifecycle_outcome_records.csv`
- `virtual_lifecycle_group_summary.csv`
- `virtual_lifecycle_distribution.csv`
- `virtual_lifecycle_shadow_readiness_gates.csv`
- `virtual_lifecycle_shadow_readiness_mega_review_report.json`

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker execution
- No Orders
- No Market Close
- No API key
- No Private endpoints
- No Signed requests
- No Live trading
- No runtime publish
- No config write
