# Step r13.32-r2 — Lifecycle Shadow Rerun with Warning-Separated Attribution Gates

## Purpose

Rerun the lifecycle shadow evaluation with evidence separated into:

- Pass Evidence
- Warning Evidence
- Blocked Evidence

This step does not lower thresholds, does not change runtime logic, does not create close orders, and does not create real orders.

## Inputs

- `memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack/exit_repair_paper_lifecycle_shadow_evaluation_report.json`
- `memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack/exit_repair_lifecycle_shadow_evaluation_records.csv`
- `memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack/exit_repair_lifecycle_shadow_attribution.csv`
- `memory/exit_repair_lifecycle_shadow_attribution_repair_drilldown/exit_repair_lifecycle_shadow_attribution_repair_report.json`
- `memory/exit_repair_lifecycle_shadow_attribution_repair_drilldown/exit_repair_false_improvement_drilldown.csv`
- `memory/exit_repair_observation_only_integration_mega_pack/exit_repair_observation_only_integration_report.json`

## Outputs

- `exit_repair_warning_separated_lifecycle_records.csv`
- `exit_repair_warning_separated_attribution_buckets.csv`
- `exit_repair_warning_separated_gates.csv`
- `exit_repair_warning_separated_evidence_summary.json`
- `exit_repair_lifecycle_shadow_warning_separated_rerun_report.json`

## Governance

- Diagnostic Rerun Only
- Warning-Separated Attribution Only
- No Threshold Lowering
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write
