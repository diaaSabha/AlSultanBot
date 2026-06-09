# CleanFull v0.45.6.9 — Forward Walk Validation for Optimized Exit/R:R

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step validates the optimized Exit/R:R variant from CleanFull v0.45.6.8 using chronological forward-walk windows. It does not introduce new entry logic, exchange adapters, API keys, private endpoints, signed requests, real orders, or live trading.

## Inputs

- `memory/exit_rr_optimization_integrity_audit/exit_rr_optimization_integrity_report.json`
- `memory/exit_rr_optimization_integrity_audit/exit_rr_optimized_virtual_trader_decisions.csv`

## Process

1. Read the selected optimized exit variant output.
2. Sort virtual trades chronologically.
3. Split the replay into train-selection context, forward-validation, and forward-test windows.
4. Validate out-of-sample net PnL, positive window share, drawdown proxy, hard-exit share, and concentration risk.
5. Produce cell-level stability attribution by market state, strategy, symbol, and timeframe.

## Outputs

- `exit_rr_forward_walk_windows.csv`
- `exit_rr_forward_walk_cell_stability.csv`
- `exit_rr_forward_walk_trade_decisions.csv`
- `exit_rr_forward_walk_comparison_summary.csv`
- `exit_rr_forward_walk_validation_report.json`

## Pass / Held

READY means the optimized Exit/R:R variant stayed positive in forward-validation and forward-test windows without concentration or integrity blockers.

HELD means the optimized variant needs recalibration before any paper runtime readiness review.
