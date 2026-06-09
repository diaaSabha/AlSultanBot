# Step r13.30-r7 — Exit Repair Shadow Replay Contract Validation

## Purpose

Validate that the frozen r13.30-r6 exit repair contract for:

`COMBINED_BALANCED_BREATHING_ROOM`

can be replayed in shadow mode and reconciled against the frozen r13.30-r5 performance snapshot.

This step is shadow replay only. It does not apply runtime exit logic, publish parameters, write config, create close orders, create real orders, or enable live trading.

## Inputs

- `memory/exit_repair_contract_freeze_review/exit_repair_contract_freeze_report.json`
- `memory/exit_repair_contract_freeze_review/exit_repair_frozen_contract_spec.json`
- `memory/exit_logic_repair_candidate_simulation/exit_logic_repair_candidate_simulation_records.csv`
- `memory/exit_repair_limited_monte_carlo_walk_forward_review/exit_repair_limited_monte_carlo_walk_forward_report.json`

## Outputs

- `exit_repair_shadow_replay_records.csv`
- `exit_repair_shadow_replay_buckets.csv`
- `exit_repair_shadow_replay_gates.csv`
- `exit_repair_shadow_replay_contract_validation_report.json`

## Checks

- Frozen contract loaded
- Candidate identity matches
- Replay record count
- Replay match percent
- Net PnL reconciliation
- Profit factor reconciliation
- Average bps reconciliation
- Bucket replay stability
- No close orders
- No real orders

## Governance

- Real Data Only
- Virtual Trader Only
- Shadow Replay Only
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write


## r1 Repair

Fixes the unit-test fixture reconciliation snapshot so the frozen source snapshot matches the generated shadow replay rows. Runtime logic, governance, and replay safety remain unchanged.
