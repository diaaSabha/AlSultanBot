# CleanFull v0.45.6.10-r3 — Forward Revalidation for Entry Recalibrated Dynamic Zone Exit

Scope: Real Data Only, Virtual Trader Only, No Real Money Execution.

This step revalidates the entry-recalibration rule discovered in v0.45.6.9-r3 without using future cells for forward windows.

It reads:

- `memory/entry_recalibration_dynamic_zone_review/entry_recalibration_normalized_trades.csv`
- `memory/entry_recalibration_dynamic_zone_review/entry_recalibration_dynamic_zone_report.json`

It creates rolling forward windows. For each out-of-sample window, it discovers the worst entry cells only from earlier windows and applies that rule to the next window.

It outputs:

- `entry_recalibration_forward_window_metrics.csv`
- `entry_recalibration_forward_disabled_cells.csv`
- `entry_recalibration_forward_cell_stability.csv`
- `entry_recalibration_forward_selected_decisions.csv`
- `entry_recalibration_forward_revalidation_report.json`

Governance remains locked:

- no API key
- no private endpoints
- no signed requests
- no real order requests
- no live trading
- no parameter publishing
