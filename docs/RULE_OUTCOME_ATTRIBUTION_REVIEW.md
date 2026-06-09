# Step r13.21 — Rule Outcome Attribution Review

## Purpose

Attribute the expanded quality candidate set by:

- rule family
- symbol
- timeframe
- market state
- diagnostic review-only edge score

This step does not create trading signals, orders, official PnL, PaperBroker records, runtime parameters, or config changes.

## Inputs

- `memory/expanded_candidate_quality_review/expanded_candidate_quality_review_report.json`
- `memory/expanded_candidate_feasibility_rerun/expanded_feasible_candidate_set_cap45.csv`

## Outputs

- `candidate_outcome_attribution_records.csv`
- `rule_outcome_attribution_groups.csv`
- `rule_outcome_attribution_distribution.csv`
- `rule_outcome_attribution_gates.csv`
- `rule_outcome_attribution_review_report.json`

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
