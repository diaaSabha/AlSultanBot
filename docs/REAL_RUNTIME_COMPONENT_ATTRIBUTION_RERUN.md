# Step r13.4-r1 — Real Runtime Component Attribution Rerun

## Purpose

This step reruns component attribution using real runtime component telemetry from r13.10-r1.

## Inputs

- `memory/runtime_component_telemetry_review_rerun_on_patched_source/runtime_component_telemetry_review_records.csv`
- `memory/runtime_component_telemetry_review_rerun_on_patched_source/runtime_component_telemetry_review_rerun_report.json`

## Outputs

- `real_runtime_component_attribution.csv`
- `real_runtime_component_pair_correlation.csv`
- `real_runtime_component_attribution_summary.csv`
- `real_runtime_component_attribution_rerun_report.json`

## Success Criteria

- 12 component attribution records
- component coverage = 12
- final_score_only_record_count = 0
- no compressed components
- no redundant component pairs
- attribution is ready for r13.8-r2 calibration rerun

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No Orders
- No Market Close
- No API key
- No Private endpoints
- No Signed requests
- No Live trading
- No runtime publish
- No config write
