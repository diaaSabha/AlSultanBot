# CleanFull v0.45.6.11-r1-r1 — Expanded Robustness + Leave-One-Symbol-Out Validation

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step is designed to answer whether the leading-symbol profit concentration is a true dependency risk or an artifact of a limited sample.

It does **not** cap or punish the leading symbol by default. It measures robustness first.

## Inputs

- `memory/expanded_replay_coverage_validation`
- `memory/exit_concentration_hard_exit_recalibration`
- `memory/exit_rr_forward_walk_validation`
- `memory/professional_dynamic_threshold_engine`

## Outputs

- `expanded_robustness_symbol_attribution.csv`
- `expanded_robustness_timeframe_attribution.csv`
- `expanded_robustness_market_state_attribution.csv`
- `leave_one_symbol_out_validation.csv`
- `expanded_robustness_period_stability.csv`
- `expanded_robustness_normalized_decisions.csv`
- `expanded_robustness_loso_report.json`

## Decision logic

The report can return:

- `EXPANDED_ROBUSTNESS_LOSO_READY_FOR_SYMBOL_ROBUSTNESS_REVIEW`
- `EXPANDED_ROBUSTNESS_LOSO_READY_FOR_PORTFOLIO_CAP_REVIEW`
- `EXPANDED_ROBUSTNESS_LOSO_HELD_FOR_SAMPLE_EXPANSION`
- `EXPANDED_ROBUSTNESS_LOSO_HELD_FOR_LEADING_SYMBOL_DEPENDENCY`
- `EXPANDED_ROBUSTNESS_LOSO_HELD_FOR_ROBUSTNESS_RECALIBRATION`

A profitable leading symbol is not considered a defect by itself. The key question is whether the remaining portfolio is still positive and sufficiently active after removing the leading symbol.
