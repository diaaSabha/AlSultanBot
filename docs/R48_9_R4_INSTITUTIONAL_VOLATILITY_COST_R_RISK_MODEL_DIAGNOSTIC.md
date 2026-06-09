# r48.9-r4 — Institutional Volatility & Cost-R Risk Model Diagnostic

Scope: diagnostic only. No repair, no parameter changes, no tuning, no orders, no paper start.

The step compares the current Cost-R geometry against institutional volatility variants:

- True Range with gap handling
- Current SMA ATR 14
- Wilder/RMA ATR 14
- EMA ATR 14
- Winsorized True Range + RMA ATR 14
- Adaptive RMA lookback 7/14/21
- NATR cross-symbol scalar diagnostics

Outputs are written under:

```text
memory/institutional_volatility_cost_r_risk_model_diagnostic/
```

Key outputs:

```text
r48_9_r4_institutional_volatility_cost_r_report.json
r48_9_r4_trade_volatility_cost_r_diagnostic.csv
r48_9_r4_model_summary.csv
r48_9_r4_symbol_model_summary.csv
r48_9_r4_risk_source_summary.csv
r48_9_r4_institutional_model_ranking.csv
```

This step does not approve paper trading and does not publish runtime parameters.
