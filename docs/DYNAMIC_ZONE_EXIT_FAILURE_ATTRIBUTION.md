# CleanFull v0.45.6.8-r3 — Dynamic Zone Exit PnL Integrity + Failure Attribution

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step reads the Professional Dynamic Zone Exit Engine output from `memory/professional_exit_rr_review` and performs trade-level integrity verification plus failure attribution. It does not optimize exits, alter parameters, call the network, or create execution artifacts.

## Inputs

- `professional_exit_rr_report.json`
- `professional_exit_rr_virtual_trader_decisions.csv`
- `professional_exit_rr_review_decisions.csv`
- `professional_dynamic_zone_scale_out_ledger.csv`
- `professional_dynamic_zone_levels.csv`
- optional dynamic threshold context from `memory/professional_dynamic_threshold_engine`

## Integrity checks

- Official PnL column: `exit_rr_realized_pnl_points`
- Official R column: `exit_rr_realized_pnl_r`
- Reconcile trade-level PnL sum to report PnL.
- Detect invalid R, R overflow suspects, PnL/R sign mismatches, duplicated trade ids, and OHLC coverage below threshold.

## Attribution outputs

- Symbol attribution
- Timeframe attribution
- Market-state attribution
- Strategy attribution
- Cell attribution
- Exit-reason attribution
- TP progress attribution: `NO_TP1`, `TP1_ONLY`, `TP2_REACHED`
- XGBoost probability band attribution, when context is available
- Recalibration candidate table

## Safety

The module is read-only with respect to trading. It does not use exchange routes, private endpoints, signed requests, account endpoints, or live trading.
