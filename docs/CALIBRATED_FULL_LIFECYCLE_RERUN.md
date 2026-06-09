# Step r13.14-r1 — Calibrated Full Lifecycle Rerun Repair

## Purpose

This repair fixes the rejection concentration gate in r13.14.

A dominant `CALIBRATED_THRESHOLD_NOT_PASSED` rejection is expected when a threshold is intentionally controlling ready share. It should not be treated as a pathological rejection concentration if ready share, hard limit, and gate retention pass.

Unexpected rejection concentrations such as risk/portfolio/exit/system blockers remain gated.

## Outputs

- `calibrated_full_lifecycle_records.csv`
- `calibrated_full_lifecycle_comparison_summary.csv`
- `calibrated_full_lifecycle_rejection_summary.csv`
- `calibrated_final_candidate_set_summary.csv`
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
