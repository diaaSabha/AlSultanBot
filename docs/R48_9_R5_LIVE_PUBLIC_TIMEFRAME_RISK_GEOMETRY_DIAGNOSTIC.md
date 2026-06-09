# r48.9-r5 — Live Public Timeframe Risk Geometry Diagnostic

Scope: diagnostic only. No repair, no parameter changes, no tuning, no orders, no paper start.

This step fetches Binance public klines only and compares Cost-R / risk geometry across:

```text
5m
15m
1h
```

It evaluates both profiles as diagnostics only:

```text
CURRENT_0_25_PCT
DIAGNOSTIC_1_00_PCT
```

Outputs:

```text
memory/live_public_timeframe_risk_geometry_diagnostic/r48_9_r5_timeframe_risk_geometry_report.json
memory/live_public_timeframe_risk_geometry_diagnostic/r48_9_r5_trade_timeframe_cost_r_geometry.csv
memory/live_public_timeframe_risk_geometry_diagnostic/r48_9_r5_timeframe_summary.csv
memory/live_public_timeframe_risk_geometry_diagnostic/r48_9_r5_symbol_timeframe_summary.csv
memory/live_public_timeframe_risk_geometry_diagnostic/r48_9_r5_risk_source_summary.csv
memory/live_public_timeframe_risk_geometry_diagnostic/r48_9_r5_timeframe_model_ranking.csv
```

The step does not approve any paper start and does not publish runtime parameters.
