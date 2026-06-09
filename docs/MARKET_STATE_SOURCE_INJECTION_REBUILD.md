# Step r13.15-r2 — Market-State Source Injection Rebuild

## Purpose

This step rebuilds market states deterministically for calibrated lifecycle records and final candidates using runtime component telemetry.

It does not recover from labels only. It derives a state from component behavior when upstream state labels are missing.

## Inputs

- `memory/calibrated_full_lifecycle_rerun/calibrated_full_lifecycle_records.csv`
- `memory/runtime_component_telemetry_review_rerun_on_patched_source/runtime_component_telemetry_review_records.csv`
- `memory/entry_engine_runtime_source_patch_validation_rerun/runtime_source_patch_validation_records.csv`

## Outputs

- `candidate_market_state_rebuilt_records.csv`
- `candidate_market_state_distribution.csv`
- `candidate_market_state_rebuild_gates.csv`
- `candidate_market_state_rebuild_report.json`
- quality-rerun compatible:
  - `calibrated_full_lifecycle_records.csv`
  - `calibrated_full_lifecycle_rerun_report.json`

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
