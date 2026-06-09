# CleanFull v0.45.6.8-r2 — Exit/R:R Trade-Level PnL Mapping Fix + No-Fallback Revalidation

Scope: real local data only, Virtual Trader only, no real-money execution.

This step repairs the previous Exit/R:R optimization review by enforcing trade-level PnL integrity.

## Core rules

1. Optimization may run only when real per-trade PnL exists or can be reconstructed from source Virtual Trader review rows.
2. The engine must never distribute a report-level total PnL equally across trades.
3. Time-open or time-decay terms may not multiply realized PnL after the fact.
4. Multiple review rows for one trade are collapsed to one trade-level result using the final review row.
5. If trade-level PnL is missing, the step returns `HELD_FOR_SOURCE_PNL_RECONSTRUCTION`.

## Outputs

- `trade_level_pnl_reconstruction.csv`
- `exit_variant_integrity_results.csv`
- `selected_exit_variant_integrity_decisions.csv`
- `exit_rr_pnl_integrity_repair_report.json`

## Approval meaning

`EXIT_RR_PNL_INTEGRITY_REPAIR_READY_FOR_FORWARD_WALK_REVALIDATION` means the optimization layer used real trade-level PnL only and did not use a fallback. It is still not permission for paper runtime, leverage, live trading, or real orders.


## r2 mapping fix

This revision explicitly recognizes `professional_exit_rr_virtual_trader_decisions.csv` and the official trade-level column `exit_rr_realized_pnl_points`. The review-row files remain useful for diagnostics, but optimization and reconciliation must be based on the Virtual Trader trade-level file first.
