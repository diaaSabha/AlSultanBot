# Step r13.38 — PaperBroker Shadow Close Contract Review Mega-Pack

## Purpose

Prepare the PaperBroker shadow close contract for `COMBINED_BALANCED_BREATHING_ROOM`.

This is contract review only. It does not execute shadow close, does not create paper close orders, does not create real orders, and does not activate runtime logic.

## Inputs

- `memory/exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack/exit_repair_controlled_paper_lifecycle_shadow_review_report.json`
- `memory/exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack/exit_repair_controlled_paper_lifecycle_shadow_summary.json`
- `memory/exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack/exit_repair_local_paper_exit_simulation_evaluation_review_report.json`
- `memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack/exit_repair_local_paper_exit_simulation_contract_review_report.json`

## Outputs

- `exit_repair_paperbroker_shadow_close_contract_spec.json`
- `exit_repair_paperbroker_shadow_close_contract_components.csv`
- `exit_repair_paperbroker_shadow_close_request_schema.csv`
- `exit_repair_paperbroker_shadow_close_boundaries.csv`
- `exit_repair_paperbroker_shadow_close_readback_requirements.csv`
- `exit_repair_paperbroker_shadow_close_governance_locks.csv`
- `exit_repair_paperbroker_shadow_close_contract_gates.csv`
- `exit_repair_paperbroker_shadow_close_contract_artifact_manifest.csv`
- `exit_repair_paperbroker_shadow_close_contract_review_report.json`

## Governance

- Contract Review Only
- No Shadow Close Execution Now
- No Paper Close Orders
- No Real Orders
- No Live Trading
- No Private Endpoints
- No Signed Request Flow
- No Order Endpoint
- No Runtime Publish
- No Config Write
- RiskEngine final authority preserved
