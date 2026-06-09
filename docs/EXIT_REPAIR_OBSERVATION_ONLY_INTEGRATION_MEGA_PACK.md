# Step r13.31 — Exit Repair Observation-Only Integration Mega-Pack

## Purpose

Integrate the `COMBINED_BALANCED_BREATHING_ROOM` exit repair read-only bridge into an observation/reporting flow only.

This mega-pack does not activate runtime exit logic, override Virtual Trader decisions, create close orders, create real orders, publish parameters, write config, or enable live trading.

## Inputs

- `memory/exit_repair_virtual_trader_readonly_bridge_review/exit_repair_virtual_trader_readonly_bridge_report.json`
- `memory/exit_repair_virtual_trader_readonly_bridge_review/exit_repair_vt_readonly_bridge_advisories.csv`
- `memory/exit_repair_shadow_replay_contract_validation/exit_repair_shadow_replay_contract_validation_report.json`
- `memory/exit_repair_shadow_replay_contract_validation/exit_repair_shadow_replay_records.csv`
- `memory/exit_repair_contract_freeze_review/exit_repair_contract_freeze_report.json`

## Outputs

- `exit_repair_observation_feed.csv`
- `exit_repair_advisory_vs_observation_comparison.csv`
- `exit_repair_observation_summary.csv`
- `exit_repair_observation_only_gates.csv`
- `exit_repair_observation_only_integration_report.json`

## Mega-Pack Scope

- Observation-only integration
- Virtual Trader report feed
- Advisory-vs-observation comparison
- Read-only guard verification
- No-influence verification
- No-close-order verification
- No-real-order verification

## Governance

- Real Data Only
- Virtual Trader Only
- Observation Only
- Read-Only Reporting Only
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write
