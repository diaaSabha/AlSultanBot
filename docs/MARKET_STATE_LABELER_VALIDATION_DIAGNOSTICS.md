# CleanFull v0.45.4.2 — Market State Labeler Validation + State Transition Diagnostics

Purpose: validate the market-state labels produced by the Adaptive Market Intelligence Mega-Step before building any state-aware selector or runtime layer.

This step is research-only. It does not activate strategy runtime, paper trading, live trading, network access, or order paths.

## Inputs

The step reads the v0.45.4.0 adaptive market intelligence output directory:

- `adaptive_market_intelligence_report.json`
- `canonical_dataset_manifest.csv`
- `market_state_timeseries.csv`
- `strategy_regime_performance_matrix.csv`
- `adaptive_selector_decisions.csv`
- `online_strategy_health_monitor.csv`
- `risk_leverage_governor_review.csv`
- `recalibration_loop_plan.csv`

## Outputs

- `market_state_labeler_validation_report.json`
- `market_state_distribution_validation.csv`
- `market_state_transition_matrix.csv`
- `market_state_run_length_summary.csv`
- `market_state_allowed_cell_alignment.csv`
- `market_state_transition_diagnostics.csv`
- `market_state_timeseries_enriched.csv`

## Decision

The step passes only when:

- source canonical dataset passed,
- required source files are present,
- state observations are sufficient,
- required states are present,
- no single state dominates beyond review limits,
- transitions are present without excessive flip noise,
- allowed selector cells are not allowed inside defensive states.

Passing this step only allows state-aware selector review. It does not allow strategy runtime, paper trading, or live trading.
