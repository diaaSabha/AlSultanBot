# CleanFull v0.45.6.3 — Strategy-State Edge Attribution + Disable Matrix

Scope: real data only, virtual trader only, no real money execution.

This step does not create a new trading strategy and does not attempt another threshold sweep. It answers the question that v0.45.6.2 exposed:

> Which market-state + strategy + symbol + timeframe cells have actual edge, and which cells must be disabled before more scoring work?

## Inputs

- `memory/intraday_opportunity_scoring/intraday_opportunity_scoring_report.json`
- `memory/intraday_opportunity_scoring/intraday_opportunity_scores.csv`
- `memory/intraday_opportunity_scoring/intraday_opportunity_decisions.csv`
- `memory/intraday_opportunity_scoring/intraday_opportunity_virtual_trader_decisions.csv`

## Outputs

- `strategy_state_edge_attribution.csv`
- `strategy_state_disable_matrix.csv`
- `strategy_state_score_band_attribution.csv`
- `strategy_state_disabled_opportunity_decisions.csv`
- `strategy_state_disabled_virtual_trader_decisions.csv`
- `disabled_cell_reasons.csv`
- `strategy_state_edge_validation_report.json`

## Cell actions

- `KEEP_EDGE_CELL`
- `KEEP_RECALIBRATE_CELL`
- `DISABLE_NEGATIVE_EDGE_CELL`
- `DISABLE_NO_EXECUTABLE_EDGE`
- `DISABLE_KILL_SWITCH_STATE`
- `INSUFFICIENT_DATA_DISABLE`
- `INSUFFICIENT_TRADES_RECALIBRATE`

The disable matrix is data-driven. No manual disable list is used for trading decisions.
