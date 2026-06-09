# Step r13.30-r4 — Exit Repair Robustness Precheck Review

## Purpose

Run a first robustness precheck on the best r13.30-r3 candidate:

`COMBINED_BALANCED_BREATHING_ROOM`

This is not a full Monte Carlo or walk-forward. It is a precheck only to verify that the repaired performance is not concentrated in one symbol, one row-order window, or one fragile stress condition.

## Inputs

- `memory/exit_logic_repair_candidate_simulation/exit_logic_repair_candidate_simulation_report.json`
- `memory/exit_logic_repair_candidate_simulation/exit_logic_repair_candidate_simulation_records.csv`

## Outputs

- `exit_repair_robustness_precheck_buckets.csv`
- `exit_repair_robustness_precheck_windows.csv`
- `exit_repair_robustness_precheck_stress.csv`
- `exit_repair_robustness_precheck_gates.csv`
- `exit_repair_robustness_precheck_report.json`

## Checks

- Bucket positivity
- Window positivity
- Stress positivity
- Top symbol concentration
- Top window concentration
- No close order violation
- No real order violation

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
