# r48.9-r3 — Live Public Cost-R / Risk Geometry Diagnostic

This step diagnoses the r48.9-r1 live-public replay cost/R geometry. It does not repair anything.

## Inputs

- `memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_live_public_replay_report.json`
- `memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_replay_trades.csv`
- `memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_live_public_candles.csv`
- Optional context: `memory/live_public_failure_attribution_component_breakdown/r48_9_r2_failure_attribution_report.json`

## Outputs

- `r48_9_r3_cost_r_risk_geometry_report.json`
- `r48_9_r3_trade_cost_r_geometry.csv`
- `r48_9_r3_symbol_cost_r_summary.csv`
- `r48_9_r3_cost_r_bucket_summary.csv`
- `r48_9_r3_risk_source_summary.csv`
- `r48_9_r3_break_even_bucket_summary.csv`

## Boundaries

No repair. No parameter changes. No tuning. No orders. No paper start.

## Diagnostic focus

- ATR value reconstruction from live public candles.
- Risk source: `FLOOR_BASED` or `ATR_BASED`.
- `cost_r = fee_r + slippage_r`.
- Required break-even win rate after cost.
- Whether cost/R geometry is mathematically unfavorable.
