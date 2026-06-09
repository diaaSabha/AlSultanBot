# Step r13.30-r5 — Limited Monte Carlo + Walk-Forward Review

## Purpose

Run a limited Monte Carlo and deterministic walk-forward style review for:

`COMBINED_BALANCED_BREATHING_ROOM`

This is still simulation-only. It does not apply runtime exit logic, publish parameters, write config, create close orders, create real orders, or enable live trading.

## Inputs

- `memory/exit_repair_robustness_precheck_review/exit_repair_robustness_precheck_report.json`
- `memory/exit_logic_repair_candidate_simulation/exit_logic_repair_candidate_simulation_records.csv`

## Outputs

- `exit_repair_limited_monte_carlo_runs.csv`
- `exit_repair_limited_walk_forward_windows.csv`
- `exit_repair_limited_stability_summary.csv`
- `exit_repair_limited_mc_wf_gates.csv`
- `exit_repair_limited_monte_carlo_walk_forward_report.json`

## Checks

- Monte Carlo pass share
- Monte Carlo positive share
- Monte Carlo decision flip share
- Walk-forward window pass share
- Walk-forward window positive share
- Top window concentration
- No close orders
- No real orders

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
