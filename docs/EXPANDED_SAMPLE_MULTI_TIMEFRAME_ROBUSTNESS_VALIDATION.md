# CleanFull v0.45.6.12 — Expanded Sample Size + Multi-Timeframe Robustness Validation

Scope: real local historical candle data only, virtual trader validation only, and no real-money execution.

This step runs before portfolio caps or allocation rules. Its purpose is to check whether the apparent leading-symbol concentration from v0.45.6.11 is stable or caused by a narrow validation sample.

The engine discovers local OHLCV CSV files, validates source coverage, builds candle-derived virtual validation events using current/past features and forward realized evaluation labels, and reports robustness by symbol, timeframe, market state, period, and leave-one-symbol-out.

Outputs:

- `expanded_sample_source_file_inventory.csv`
- `expanded_sample_multitimeframe_validation_events.csv`
- `expanded_sample_symbol_attribution.csv`
- `expanded_sample_timeframe_attribution.csv`
- `expanded_sample_market_state_attribution.csv`
- `expanded_sample_leave_one_symbol_out.csv`
- `expanded_sample_period_stability.csv`
- `expanded_sample_multitimeframe_robustness_report.json`

The step may return HELD if the local project does not contain enough historical files or enough timeframes. That is a data-coverage hold, not a trading failure.

Permanent boundaries remain: no network, no API key, no private endpoint, no signed request, no real order, and no live trading.
