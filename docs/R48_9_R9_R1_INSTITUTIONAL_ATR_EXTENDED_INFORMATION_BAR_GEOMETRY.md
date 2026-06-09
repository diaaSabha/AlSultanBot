# r48.9-r9-r1-hotfix — Institutional ATR + Risk Geometry on Extended Information Bars Contract Alignment Hotfix

## Scope

This step consumes the approved r48.9-r8-r3 extended event tape and information bars from:

`memory\institutional_event_tape_extended_imbalance_public`

It computes ATR, adaptive volatility, stop/risk geometry, cost_r, TCA-adjusted cost_r review-only, break-even win rate, and candidate geometry gates on event-time information bars.

## Hard boundaries

- No replay validation.
- No runtime parameter publish.
- No orders.
- No paper start.
- No parameter tuning.
- No entry/exit/XGB/sizing/symbol-filter changes.
- No fixed timeframe klines.

## Required source contract

The r8-r3 source report must show:

- `r48_9_r8_r3_status=EXTENDED_IMBALANCE_BAR_COVERAGE_EXPANSION_COMPLETED`
- `r48_9_r8_r3_decision=EXTENDED_IMBALANCE_BAR_COVERAGE_READY_FOR_R9_R1_ATR_GEOMETRY_NO_REPLAY`
- `r9_r1_atr_geometry_allowed_for_review=True`
- `coverage_failure_count=0`
- `r9_readiness_failure_count=0`
- `fixed_timeframe_klines_used=False`
- `replay_validation_executed=False`

## Outputs

Outputs are written to:

`memory\institutional_atr_geometry_on_extended_information_bars`

Key files:

- `r48_9_r9_r1_atr_extended_information_bar_geometry_report.json`
- `r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv`
- `r48_9_r9_r1_atr_extended_information_bar_geometry_summary.csv`
- `r48_9_r9_r1_extended_information_bar_geometry_candidates.csv`
- `r48_9_r9_r1_time_engine_risk_contract_audit.csv`

## Decision logic

A READY decision means geometry-only candidates exist for a later information-bar replay review. It does not authorize replay, paper trading, orders, live trading, or runtime changes.


## Hotfix alignment

- Missing `trade_level_source_used` in the r8-r3 report is no longer fatal when public `/api/v3/aggTrades`, positive `source_trade_count`, zero coverage failures, and r9 readiness are present.
- `duration_ms == 0` is allowed as an event-time same-millisecond collision diagnostic. Only `duration_ms < 0` is fatal.
- No replay, runtime publish, orders, paper start, or parameter tuning are introduced.
