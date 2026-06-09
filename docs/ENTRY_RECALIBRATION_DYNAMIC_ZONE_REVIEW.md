# CleanFull v0.45.6.9-r3 — Entry Recalibration Review for Dynamic Zone Exit

Scope: Real Data Only, Virtual Trader Only, No Real Money Execution.

This step reads the professional dynamic zone exit trade-level output and analyzes which entries should be disabled, tightened, or forwarded for recalibration review. It does not place orders, does not call exchange APIs, and does not publish parameters.

## Inputs

- `memory/professional_exit_rr_review/professional_exit_rr_virtual_trader_decisions.csv`
- `memory/professional_exit_rr_review/professional_exit_rr_report.json`
- `memory/professional_dynamic_threshold_engine/professional_dynamic_threshold_decisions.csv`
- `memory/professional_dynamic_threshold_engine/professional_dynamic_thresholds.csv`

## Outputs

- `entry_recalibration_normalized_trades.csv`
- `entry_recalibration_cell_attribution.csv`
- `entry_recalibration_symbol_attribution.csv`
- `entry_recalibration_timeframe_attribution.csv`
- `entry_recalibration_market_state_attribution.csv`
- `entry_recalibration_strategy_attribution.csv`
- `entry_recalibration_exit_reason_attribution.csv`
- `entry_recalibration_probability_band_attribution.csv`
- `entry_recalibration_threshold_sweep.csv`
- `entry_recalibration_disable_or_recalibrate_candidates.csv`
- `entry_recalibration_selected_virtual_decisions.csv`
- `entry_recalibration_dynamic_zone_report.json`

## Decision

The step can only produce review decisions. Any selected filter must be forward-revalidated before it can become a candidate rule. Performance approval, live readiness, parameter publishing, and real-money execution remain blocked.
