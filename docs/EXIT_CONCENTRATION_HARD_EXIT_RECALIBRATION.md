# CleanFull v0.45.6.10 — Exit Concentration + Hard-Exit Recalibration

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step consumes the forward-walk validation outputs from v0.45.6.9 and performs a safety recalibration focused on two blockers:

1. hard-exit share too high
2. single-symbol PnL concentration too high

The module does not add entries, does not call exchange endpoints, and does not create real order requests. It only reclassifies excessive hard exits into staged virtual exit actions and applies conservative concentration haircuts to stress-test whether the forward-walk edge remains usable after reducing dependence on one symbol or hard exits.

Outputs:

- `exit_concentration_recalibrated_decisions.csv`
- `exit_symbol_concentration_report.csv`
- `source_exit_symbol_concentration_report.csv`
- `exit_recalibration_cell_attribution.csv`
- `exit_concentration_hard_exit_recalibration_report.json`

Decision:

- `EXIT_CONCENTRATION_HARD_EXIT_RECALIBRATION_READY_FOR_STABILITY_REPLAY`
- or `EXIT_CONCENTRATION_HARD_EXIT_RECALIBRATION_HELD_FOR_EXIT_RULE_REDESIGN`
