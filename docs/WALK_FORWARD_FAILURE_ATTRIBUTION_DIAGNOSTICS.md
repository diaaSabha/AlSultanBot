# CleanFull v0.45.4.2 — Walk-Forward Failure Attribution + Regime/Window Diagnostics / No Strategy Runtime

## Purpose

This step consumes the completed v0.45.3.9 retained-context walk-forward validation outputs and explains why the retained BREAKOUT_VOLUME_CONFIRMATION edge was held as not stable.

It is diagnostic only. It does not run a new walk-forward, does not run a heavy backtest, does not create strategy runtime signals, does not create paper or real orders, and does not enable live trading.

## Inputs

- `memory/retained_context_walk_forward_validation/LOCAL-CLEANFULL-4539-RETAINED-CONTEXT-WALK-FORWARD/retained_context_walk_forward_report.json`
- `memory/retained_context_walk_forward_validation/LOCAL-CLEANFULL-4539-RETAINED-CONTEXT-WALK-FORWARD/retained_context_walk_forward_window_matrix.csv`
- `memory/retained_context_walk_forward_validation/LOCAL-CLEANFULL-4539-RETAINED-CONTEXT-WALK-FORWARD/retained_context_walk_forward_symbol_timeframe_matrix.csv`
- `memory/context_filter_calibration_threshold_sweep/LOCAL-CLEANFULL-4537-CONTEXT-FILTER-CALIBRATION/context_filter_calibration_retained_events.csv`

## Diagnostics

The module produces attribution for:

- Failed non-overlapping windows
- Failure reasons per window
- Symbol/timeframe loss contribution
- Exit reason loss contribution
- Diagnostic suggestions for recalibration

## Output decision

The step is expected to complete with a recalibration-ready diagnostic decision if v0.45.3.9 was held as not stable. It does not unlock out-of-sample review, paper trading, strategy routing, orders, or live trading.

## Governance

- No strategy runtime
- No new walk-forward execution
- No heavy full backtest
- No network
- No API key
- No private endpoints
- No signed requests
- No order route
- No paper fills
- No real orders
- No live trading
