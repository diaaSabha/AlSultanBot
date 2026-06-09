# r48.9-r9 — Institutional ATR + Risk Geometry on Information Bars

Scope: diagnostic-only ATR and stop/risk geometry over r48.9-r8-r1 information bars.

## Hard constraints

- No replay validation.
- No runtime parameter publishing.
- No orders.
- No paper start.
- No parameter tuning.
- No entry/exit/XGB/sizing/symbol-filtering changes.
- No fixed timeframe klines inside the engine.

## Source contract

The step consumes:

- `memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_event_time_strict_report.json`
- `memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_information_bars.csv`
- Optional review-only TCA: `r48_9_r8_r1_adaptive_tca_review.csv`

The engine rejects any kline/timeframe dependency. The input must be event-time bars with `event_clock_valid=True` and `source_timeframe_used=False`.

## Calculations

For every `symbol × bar_type`:

1. Event true range with previous event close gap component.
2. Causal true-range capping.
3. Wilder RMA ATR and adaptive ATR.
4. NATR on information bars.
5. Review-only stop/risk geometry.
6. Cost-R and break-even win-rate.
7. TCA-adjusted cost-R as review-only; it does not update the runtime cost floor.

## Outputs

- `r48_9_r9_atr_information_bar_geometry_report.json`
- `r48_9_r9_atr_information_bar_geometry_rows.csv`
- `r48_9_r9_atr_information_bar_geometry_summary.csv`
- `r48_9_r9_information_bar_geometry_candidates.csv`
- `r48_9_r9_time_engine_risk_contract_audit.csv`

## Decision meaning

`READY_FOR_INFORMATION_BAR_REPLAY_REVIEW_NO_RUNTIME_CHANGE` means only that information-bar ATR/risk geometry passed diagnostic gates. It is not a profitability proof and not approval to start paper trading.

`REMEDIATION_REQUIRED` means the information-bar risk geometry, source contract, or sample size is not acceptable.
