# Step r13.20 — Expanded Candidate Quality Review

## Purpose

Review the quality of the cap45 feasible candidate set produced by Step r13.19.

Input:

- `memory/expanded_candidate_feasibility_rerun/expanded_feasible_candidate_set_cap45.csv`

This is a review-only step. It does not create trade signals, PaperBroker instructions, orders, or runtime parameters.

## Outputs

- `expanded_candidate_quality_distribution.csv`
- `expanded_candidate_quality_score_bands.csv`
- `expanded_candidate_quality_gates.csv`
- `expanded_candidate_quality_findings.csv`
- `expanded_candidate_quality_review_report.json`

## What is reviewed

- candidate count
- symbol/timeframe/state diversity
- score distribution
- threshold-pass mix
- concentration
- readiness for rule-outcome attribution review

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
