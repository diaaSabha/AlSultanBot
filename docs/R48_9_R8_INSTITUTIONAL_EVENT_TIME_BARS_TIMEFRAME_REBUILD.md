# r48.9-r8 — Institutional Event-Time Information Bar Engine + Timeframe Contract Rebuild

Version: `0.45.7.48-r48.9-r8`

## Purpose

This Mega Step replaces fixed time-kline decision sampling with an event/information-time data layer.
It does **not** run replay validation and does **not** approve paper start.

## Implemented components

- Trade-level source contract using public Binance `aggTrades` rows or a local trade CSV.
- Tick bars.
- Volume bars.
- Dollar / notional bars.
- Tick imbalance bars.
- Volume imbalance bars.
- Dollar imbalance bars.
- Tick-rule signing with buyer-maker fallback for first/equal-price trades.
- Fractional differentiation feature rows for memory-preserving multi-horizon diagnostics.
- Explicit timeframe contract verifying no fixed kline interval is used in bar construction.

## Strict exclusions

- No fixed-timeframe klines.
- No 5m/15m/1h decision clock.
- No replay validation.
- No runtime publish.
- No paper start.
- No orders.
- No entry/exit/XGB/sizing/symbol-filter changes.
- No parameter tuning.

## Expected output

`memory/institutional_event_time_information_bars/`

- `r48_9_r8_event_time_bar_rebuild_report.json`
- `r48_9_r8_information_bars.csv`
- `r48_9_r8_information_bar_summary.csv`
- `r48_9_r8_fractional_diff_features.csv`
- `r48_9_r8_source_public_agg_trades.csv` when live public fetching is used

## Decision meaning

Passing r48.9-r8 means only:

`EVENT_TIME_INFORMATION_BARS_READY_FOR_ATR_GEOMETRY_ON_INFORMATION_BARS_REVIEW_NO_REPLAY`

It does not prove profitability. It only creates the institutional event-time bar layer that later steps must use.
