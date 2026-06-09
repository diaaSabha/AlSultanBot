# Step r13.4 — Composite Score Engine Component Attribution + Raw Feature Spread Repair

## Purpose

This step moves below the final compressed `entry_stack_score`.

It identifies which component or engine behavior causes score compression:

- component low variance
- hard clipping
- weight dominance
- normalization / z-score usage
- sigmoid usage
- early clipping before weighting

## Outputs

- `component_distribution_stats.csv`
- `engine_static_findings.csv`
- `component_weight_attribution.csv`
- `component_repair_recommendations.csv`
- `composite_score_component_attribution_repair_report.json`

## Review Logic

If r13.2 confirmed score compression and r13.3 found no safe final-score decompression candidate, this step checks component-level data and source code patterns.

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
