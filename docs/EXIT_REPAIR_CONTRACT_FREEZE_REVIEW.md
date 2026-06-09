# Step r13.30-r6 — Exit Repair Contract Freeze Review

## Purpose

Freeze the contract/specification for the successful exit repair candidate:

`COMBINED_BALANCED_BREATHING_ROOM`

This is freeze-only. It does not apply the exit repair to runtime, publish parameters, write config, create close orders, create real orders, or enable live trading.

## Inputs

- `memory/exit_repair_limited_monte_carlo_walk_forward_review/exit_repair_limited_monte_carlo_walk_forward_report.json`
- `memory/exit_repair_limited_monte_carlo_walk_forward_review/exit_repair_limited_monte_carlo_runs.csv`
- `memory/exit_repair_limited_monte_carlo_walk_forward_review/exit_repair_limited_walk_forward_windows.csv`
- `memory/exit_repair_limited_monte_carlo_walk_forward_review/exit_repair_limited_stability_summary.csv`
- `memory/exit_repair_limited_monte_carlo_walk_forward_review/exit_repair_limited_mc_wf_gates.csv`

## Outputs

- `exit_repair_frozen_contract_spec.json`
- `exit_repair_frozen_artifact_manifest.csv`
- `exit_repair_contract_freeze_gates.csv`
- `exit_repair_contract_freeze_report.json`
- `EXIT_REPAIR_CONTRACT_FREEZE_REPLAY_INSTRUCTIONS.md`
- `EXIT_REPAIR_CONTRACT_FREEZE_READY.marker`
- `frozen_artifacts/*`

## Frozen Components

- Time Decay Relaxation
- ATR Based Trailing Expansion
- HOLD/VETO Noise Filter
- Cost-Aware Exit Hurdle

## Governance

- Real Data Only
- Virtual Trader Only
- Freeze Only
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write
