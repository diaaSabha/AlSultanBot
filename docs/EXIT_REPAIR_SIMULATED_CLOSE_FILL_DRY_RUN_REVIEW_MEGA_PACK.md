# Step r13.35 — Simulated Close-Fill Dry Run Review Mega-Pack

## Purpose

Run a local-only simulated close-fill dry run for `COMBINED_BALANCED_BREATHING_ROOM`, using the r13.34 local simulation contract and r13.32-r2 warning-separated lifecycle records.

This is a local simulation dry run only. It creates simulated fill records and readback/reconciliation artifacts in local memory. It does not create close orders, does not submit orders, does not use private endpoints, does not use signed request flow, and does not activate runtime logic.

## Inputs

- `memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack/exit_repair_local_paper_exit_simulation_contract_review_report.json`
- `memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack/exit_repair_local_paper_exit_simulation_contract_spec.json`
- `memory/exit_repair_lifecycle_shadow_warning_separated_rerun/exit_repair_lifecycle_shadow_warning_separated_rerun_report.json`
- `memory/exit_repair_lifecycle_shadow_warning_separated_rerun/exit_repair_warning_separated_lifecycle_records.csv`

## Outputs

- `exit_repair_simulated_close_fill_records.csv`
- `exit_repair_position_before_after_readback.csv`
- `exit_repair_simulated_close_pnl_reconciliation.csv`
- `exit_repair_risk_envelope_readback.csv`
- `exit_repair_no_order_audit.csv`
- `exit_repair_simulated_close_fill_dry_run_gates.csv`
- `exit_repair_simulated_close_fill_dry_run_summary.json`
- `exit_repair_simulated_close_fill_dry_run_artifact_manifest.csv`
- `exit_repair_simulated_close_fill_dry_run_review_report.json`

## Governance

- Local Simulation Dry Run Only
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Private Endpoints
- No Signed Request Flow
- No Order Endpoint
- No Runtime Publish
- No Config Write
