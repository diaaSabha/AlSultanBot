# Step r13.7 — Entry Stack Component Telemetry Expansion

## Purpose

This step expands lifecycle records with enough entry-stack component telemetry so the system is not dependent on `entry_stack_score` alone.

It creates review-only component columns:

- telemetry_momentum_score
- telemetry_trend_score
- telemetry_breakout_score
- telemetry_volume_score
- telemetry_liquidity_score
- telemetry_volatility_score
- telemetry_regime_score
- telemetry_orderflow_proxy_score
- telemetry_conviction_score
- telemetry_risk_context_score
- telemetry_rr_quality_score
- telemetry_noise_penalty_score

## Why

r13.6-r1 proved mapping works, but only two components were available. That is insufficient for robust composite score calibration.

## Outputs

- `expanded_entry_stack_component_telemetry_records.csv`
- `expanded_component_distribution_stats.csv`
- `component_telemetry_readiness_checks.csv`
- `entry_stack_component_telemetry_expansion_report.json`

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
