# Step r13.32-r1 — Lifecycle Shadow Attribution Repair / False-Improvement Drilldown

## Purpose

Diagnose why r13.32 was held even though global lifecycle performance improved.

This step is a diagnostic repair only. It explains failed attribution buckets and false-improvement records without lowering thresholds, changing runtime logic, creating close orders, or enabling any execution.

## Inputs

- `memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack/exit_repair_paper_lifecycle_shadow_evaluation_report.json`
- `memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack/exit_repair_lifecycle_shadow_evaluation_records.csv`
- `memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack/exit_repair_lifecycle_shadow_attribution.csv`
- `memory/exit_repair_observation_only_integration_mega_pack/exit_repair_observation_only_integration_report.json`

## Outputs

- `exit_repair_false_improvement_drilldown.csv`
- `exit_repair_failed_attribution_bucket_drilldown.csv`
- `exit_repair_false_improvement_family_summary.csv`
- `exit_repair_attribution_repair_gates.csv`
- `exit_repair_attribution_repair_recommendation.json`
- `exit_repair_lifecycle_shadow_attribution_repair_report.json`

## Scope

- Explain failed attribution buckets
- Drill down false-improvement records
- Classify failure families
- Recommend lifecycle shadow rerun mode
- Preserve no runtime/no close/no real-order governance

## Governance

- Diagnostic Repair Only
- No Threshold Lowering
- No Runtime Change
- No Parameter Change
- No Close Orders
- No Real Orders
- No Live Trading
- No Runtime Publish
- No Config Write


## r1-r1 Repair

Fixes a gate constructor argument bug in `NO_CONTROLLED_READINESS_NOW`. No threshold lowering, no runtime change, no close orders, and no real orders.
