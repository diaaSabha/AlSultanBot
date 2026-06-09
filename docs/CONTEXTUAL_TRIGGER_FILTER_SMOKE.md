# CleanFull v0.45.3.5 — Contextual Trigger Filter Smoke / No Strategy Runtime

This step consumes the approved v0.45.3.4 professional triple-barrier event labels and adds contextual filters before any strategy runtime exists.

It is not a backtest and does not create trade instructions. It classifies already-labeled research events into accepted or rejected contextual candidates.

## Filters

- `wick_liquidity_sweep`: wick rejection must occur near a sweep/recovery context.
- `breakout_volume_confirmation`: breakout must confirm with volume expansion.
- `compression_breakout_setup`: breakout setup must follow compressed range / reduced volatility.
- `cross_sectional_top_gainer`: relative-strength events must be strong versus the symbol universe.
- `range_mean_reversion_context`: mean-reversion candidates must remain inside a bounded range and near an edge.

## Boundaries

- No strategy runtime.
- No backtest engine.
- No orders.
- No paper broker.
- No live trading.
- No network/API/private/signed routes.
- No ML, EV, Kelly, or leverage execution.

## Decision impact

If the filter produces usable coverage and rejects a meaningful share of blind events, the next step can inspect context-conditioned label quality. If not, thresholds must be calibrated before any trigger smoke.
