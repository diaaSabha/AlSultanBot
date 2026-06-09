# r48.9-r2 — Live Public Failure Attribution + Component Contribution Breakdown

Diagnostic-only mega step after r48.9-r1 live-public profitability replay failed.

## Purpose

This step does not repair anything. It explains why the live-public replay failed and ranks the next repair target by component contribution.

## Inputs

- `memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_live_public_replay_report.json`
- `memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_replay_trades.csv`

## Outputs

- `r48_9_r2_failure_attribution_report.json`
- `r48_9_r2_failure_component_contributions.csv`
- `r48_9_r2_failure_attribution_all_buckets.csv`
- `r48_9_r2_symbol_breakdown.csv`
- `r48_9_r2_regime_breakdown.csv`
- `r48_9_r2_probability_bucket_breakdown.csv`
- `r48_9_r2_entry_score_bucket_breakdown.csv`
- `r48_9_r2_exit_reason_breakdown.csv`
- `r48_9_r2_cost_impact_breakdown.csv`
- `r48_9_r2_remediation_priority_plan.csv`

## Fixed boundaries

No Parameter Changes. No Tuning. No Orders. No Paper Start. No API key. No private endpoints. No signed requests.

## Decision

This step can pass only as an attribution step. It never allows controlled paper pilot start.
