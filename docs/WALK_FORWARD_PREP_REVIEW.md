# CleanFull v0.45.4.2 — Walk-Forward Prep Review / Calibration Output Integrity / No Heavy Backtest

This step validates the integrity of the calibrated context-filter output produced by CleanFull v0.45.3.7 before any walk-forward validation is allowed.

## Purpose

The step answers one question only:

> Is the retained calibrated context-filter candidate internally consistent enough to prepare a retained-context-only walk-forward validation?

It does **not** execute a strategy, run a heavy backtest, create orders, activate a router, connect to Binance, use API keys, introduce ML/EV/Kelly/leverage, or enable live trading.

## Inputs

The step consumes only existing v0.45.3.7 outputs:

- `context_filter_calibration_report.json`
- `context_filter_calibration_candidate_sweep.csv`
- `context_filter_calibration_best_candidates.csv`
- `context_filter_calibration_family_decision_map.csv`
- `context_filter_calibration_retained_events.csv`

## Checks

The review validates:

- source calibration completed and passed
- retained family count matches the approved calibration decision
- retained event count matches the best passed candidate
- retained event count is above the minimum sample threshold
- retained distribution is not dangerously concentrated in one symbol or timeframe
- retained context family is the expected calibrated family
- no walk-forward, heavy backtest, strategy runtime, orders, or live trading occurred

## Outputs

The step writes:

- `walk_forward_prep_review_report.json`
- `walk_forward_prep_integrity_checks.csv`
- `walk_forward_prep_symbol_timeframe_distribution.csv`
- `walk_forward_candidate_config.json`

## Decision

If all integrity and concentration checks pass, the next allowed step is:

`CleanFull v0.45.4.2 — Non-Overlapping Walk-Forward Validation / Retained Context Only`

If any check fails, the project remains held for calibration output review.
