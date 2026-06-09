# Step r13.6-r1 — Entry Stack Patch Calibration Repair

## Purpose

This step repairs the r13.6 outcome by:

- mapping actual component columns from `component_distribution_stats.csv`
- ensuring components are used instead of final-score fallback
- controlling component gain
- controlling repaired/original blend
- targeting a safe above-0.70 activation share

## Why

r13.6 proved decompression works, but it overshot:

- `repaired_above_070_share_percent=22.32`
- `component_count_positive=False`

This step fixes both issues.

## Outputs

- `component_mapping_review.csv`
- `gain_control_calibration_grid.csv`
- `selected_gain_control_calibration.json`
- `calibrated_entry_stack_score_records.csv`
- `calibrated_entry_stack_distribution_comparison.csv`
- `entry_stack_patch_calibration_repair_report.json`

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker activation
- No Orders
- No Market Close
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
- No runtime publish
- No config write
