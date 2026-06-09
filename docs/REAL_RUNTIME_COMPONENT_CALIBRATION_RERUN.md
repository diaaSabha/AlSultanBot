# Step r13.8-r2 — Real Runtime Component Calibration Rerun

## Purpose

This step selects a safe gain/weight/threshold calibration using real runtime components and r13.4-r1 attribution.

## Inputs

- `memory/runtime_component_telemetry_review_rerun_on_patched_source/runtime_component_telemetry_review_records.csv`
- `memory/real_runtime_component_attribution_rerun/real_runtime_component_attribution.csv`

## Outputs

- `real_runtime_component_calibration_grid.csv`
- `selected_component_calibration_weights.csv`
- `real_runtime_component_calibrated_scores.csv`
- `real_runtime_component_calibration_rerun_report.json`

## Safety

The step is review-only. It does not publish parameters, does not write config, does not run paper execution, and does not create orders.

## Success Criteria

- safe calibration selected
- above-threshold share within target/hard range
- variance preserved
- noisy component weight capped
- overshoot prevented
- ready for lifecycle replay review
