# Step r13.30-r3 — Exit Logic Repair Candidate Simulation

## Purpose

Simulate cost-aware and winner breathing-room exit repair candidates using r13.30-r2-r2 attribution outputs.

This step is simulation only. It does not change runtime exit logic, publish parameters, write config, create close orders, create real orders, or enable live trading.

## Inputs

- `memory/cost_aware_exit_profitability_repair_attribution/cost_aware_exit_profitability_repair_attribution_report.json`
- `memory/cost_aware_exit_profitability_repair_attribution/exit_cost_attribution_records.csv`
- `memory/paper_exit_decision_performance_review_mega/paper_exit_decision_records.csv`

## Candidate Variants

- `BASELINE_R13_30_R1`
- `TIME_DECAY_1_5X`
- `TIME_DECAY_2_0X`
- `ATR_TRAILING_1_5X`
- `HOLD_VETO_NOISE_FILTER`
- `MIN_NET_BPS_COST_HURDLE`
- `COMBINED_BALANCED_BREATHING_ROOM`

## Outputs

- `exit_logic_repair_candidate_simulation_records.csv`
- `exit_logic_repair_candidate_summary.csv`
- `exit_logic_repair_candidate_bucket_attribution.csv`
- `exit_logic_repair_candidate_safety_reconciliation.csv`
- `exit_logic_repair_candidate_simulation_report.json`

## Governance

- Real Data Only
- Virtual Trader Only
- Simulation Only
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write
