# Step r13.13 — Calibrated Lifecycle Replay Review

## Purpose

This step reviews the selected r13.8-r2 calibration inside lifecycle flow without activating runtime, paper execution, PaperBroker, orders, or live trading.

## Inputs

- `memory/real_runtime_component_calibration_rerun/real_runtime_component_calibrated_scores.csv`
- `memory/real_runtime_component_calibration_rerun/real_runtime_component_calibration_rerun_report.json`
- `memory/virtual_trader_full_lifecycle_replay/virtual_trader_full_lifecycle_replay_records.csv`

## Outputs

- `calibrated_lifecycle_replay_records.csv`
- `calibrated_lifecycle_state_summary.csv`
- `calibrated_lifecycle_gate_summary.csv`
- `calibrated_lifecycle_replay_review_report.json`

## Success Criteria

- ready share improves from old 0.12 percent baseline
- ready share stays within controlled target range
- no ready flood / overshoot
- final-score-only records absent
- risk / portfolio / exit gates remain preserved
- no execution and no runtime publish
