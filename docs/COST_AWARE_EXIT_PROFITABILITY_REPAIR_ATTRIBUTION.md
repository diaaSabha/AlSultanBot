# Step r13.30-r2-r2 — Cost-Aware Exit Profitability + Winner Breathing Room Repair Attribution

## Purpose

Diagnose why r13.30-r1 produced a negative realized paper PnL after costs even with a high win rate.

This step is attribution and repair planning only. It does not change exit logic, publish parameters, write config, create close orders, create real orders, or enable live trading.

## Inputs

- `memory/paper_exit_decision_performance_review_mega/paper_exit_decision_performance_review_mega_report.json`
- `memory/paper_exit_decision_performance_review_mega/paper_exit_decision_records.csv`

## Outputs

- `exit_cost_attribution_records.csv`
- `exit_cost_bucket_attribution.csv`
- `exit_profitability_repair_candidates.csv`
- `cost_aware_exit_repair_gate_review.csv`
- `cost_aware_exit_profitability_repair_attribution_report.json`

## Diagnostics

- Gross PnL vs net PnL
- Fees and slippage cost drag
- Gross-positive/net-negative trades
- Bucket-level expectancy after costs
- Worst symbol/timeframe/state/exit-reason buckets
- Repair candidate list

## Governance

- Real Data Only
- Virtual Trader Only
- Attribution Only
- No Exit Logic Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write


## r1 Enhancement

Adds winner breathing room attribution for time-decay relaxation, ATR-based trailing expansion, and HOLD/VETO noise filtering. This remains attribution only and applies no runtime or parameter changes.


## r2 Repair

Breathing-room candidates are now mandatory attribution candidates when expectancy is negative after costs or winners are thin/gross-choked. Still no runtime or parameter changes are applied.
