# Step r13.30-r8 — Exit Repair Virtual Trader Read-Only Bridge Review

## Purpose

Create a read-only diagnostic bridge from the frozen exit repair contract and shadow replay output into a Virtual Trader advisory layer.

Candidate:

`COMBINED_BALANCED_BREATHING_ROOM`

This bridge is advisory and diagnostic only. It must not override Virtual Trader decisions, change exit decisions, publish parameters, create close orders, create real orders, or enable live trading.

## Inputs

- `memory/exit_repair_shadow_replay_contract_validation/exit_repair_shadow_replay_contract_validation_report.json`
- `memory/exit_repair_shadow_replay_contract_validation/exit_repair_shadow_replay_records.csv`
- `memory/exit_repair_contract_freeze_review/exit_repair_contract_freeze_report.json`
- `memory/exit_repair_contract_freeze_review/exit_repair_frozen_contract_spec.json`

## Outputs

- `exit_repair_vt_readonly_bridge_advisories.csv`
- `exit_repair_vt_readonly_bridge_summary.csv`
- `exit_repair_vt_readonly_bridge_gates.csv`
- `exit_repair_virtual_trader_readonly_bridge_report.json`

## Checks

- Shadow replay source ready
- Frozen contract source ready
- Candidate identity matches
- Advisory coverage
- Shadow replay match preservation
- Read-only guard pass
- No Virtual Trader override
- No exit decision change
- No close order
- No real order

## Governance

- Real Data Only
- Virtual Trader Only
- Read-Only Bridge Only
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write
