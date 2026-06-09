# Step r13.8-r1 — Expanded Telemetry Component Attribution + Calibration Rerun / Selection Repair

This repair fixes r13.8 unit failures where the calibration grid could return `selected=None`.

## Changes

- Adds safe partial diagnostic selection.
- Adds fallback diagnostic selection.
- Keeps full-pass status separate from selected candidate existence.
- Does not publish runtime/config.
- Does not enable PaperBroker/orders.

## Outputs

- expanded_component_attribution_stats.csv
- expanded_telemetry_gain_calibration_grid.csv
- selected_expanded_telemetry_calibration.json
- expanded_telemetry_calibrated_score_records.csv
- expanded_telemetry_distribution_comparison.csv
- expanded_telemetry_component_calibration_rerun_report.json
