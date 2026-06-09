# Step r13.15 — Final Candidate Quality Review

## Purpose

This step reviews the final calibrated lifecycle candidate set from r13.14-r1 before any PaperBroker or shadow review.

## Inputs

- `memory/calibrated_full_lifecycle_rerun/calibrated_full_lifecycle_records.csv`
- `memory/calibrated_full_lifecycle_rerun/calibrated_full_lifecycle_rerun_report.json`

## Outputs

- `final_candidate_quality_records.csv`
- `final_candidate_distribution.csv`
- `final_candidate_quality_gates.csv`
- `final_candidate_quality_review_report.json`

## Checks

- candidate count
- ready share
- score distribution
- score margin above threshold
- symbol/timeframe/market-state concentration
- state diversification advisory warning
- no execution/no orders/no runtime publish

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No Orders
- No Market Close
- No API key
- No Private endpoints
- No Signed requests
- No Live trading
- No runtime publish
- No config write
