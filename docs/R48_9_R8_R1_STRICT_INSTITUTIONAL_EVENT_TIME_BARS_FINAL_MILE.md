# r48.9-r8-r1 — Strict Institutional Event-Time Information Bars + Final Mile Contracts

Version: `0.45.7.48-r48.9-r8-r1`

## Official scope

This step rebuilds the timeframe layer. It rejects classic fixed-time kline/candle sources inside the engine and creates event/information bars from trade-level data only.

It is not replay validation, not runtime publishing, not paper start, not trading, and not profitability proof.

## Hard requirements implemented

1. Full rejection of kline/timeframe source columns inside the engine.
2. Source quality contract for public `aggTrades` or local trade CSV.
3. Adaptive dollar/notional bar target per symbol using rolling notional liquidity.
4. Information bar diagnostics:
   - `dollar_value_cv`
   - `volume_cv`
   - `duration_cv`
   - `return_variance_stability`
   - `event_density_stability`
5. Fractional differentiation diagnostics:
   - stationarity proxy
   - memory preservation correlation
   - d-grid review with `runtime_tuning_used=False`
6. Stronger imbalance bar contract:
   - expected ticks
   - expected imbalance
   - threshold drift summary
   - closure reason distribution
7. Clear report verdict:
   - `institutional_time_engine_verdict=READY`
   - or `institutional_time_engine_verdict=REMEDIATION_REQUIRED`

## Final Mile contracts added as review-only

### Market Microstructure / L2 OFI

The module includes an L2 quote schema and OFI calculation based on best bid/ask price and size changes. It aggregates OFI into micro-windows, default 100 ms.

No sizing command is sent. `sizing_green_light_sent=False`.

### Adaptive TCA

The module computes realized slippage bps:

`abs(execution_vwap - decision_price) / decision_price * 10000`

Then updates an EMA expected cost model.

No runtime cost floor is updated. `cost_floor_runtime_updated=False`.

### Beta hedging / market neutrality

The module computes portfolio beta and review-only hedge notional.

No short order is created. `hedge_order_created=False` and `short_order_created=False`.

### XAI / SHAP-style decision review

The module creates JSONL review records for explainability. These are review-only additive Shapley-style driver logs and do not create a trade decision or order signal.

## Safety invariants

- `replay_validation_executed=False`
- `runtime_parameters_published=False`
- `paper_order_created=False`
- `real_order_created=False`
- `paper_trading_started=False`
- `live_trading=False`
- `entry_logic_changed=False`
- `exit_logic_changed=False`
- `xgb_retrained=False`
- `sizing_modified=False`
- `symbol_filtering_changed=False`
- `hedge_order_created=False`

## Next step only after approval

If r48.9-r8-r1 passes locally, the next step is not replay and not paper start. The next step should be:

`r48.9-r9 — Institutional ATR + Risk Geometry on Information Bars / No Replay / No Runtime Publish / No Orders / No Paper Start`
