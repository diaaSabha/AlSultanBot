# CleanFull v0.45.6.1-r1 — Opportunity Filter Validation + Threshold Calibration

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step consumes the approved output from v0.45.6.0-r2 and calibrates the opportunity filter thresholds before any AI advisory layer or further execution layer.

## Inputs

- `memory/intraday_opportunity_scoring/intraday_opportunity_scoring_report.json`
- `memory/intraday_opportunity_scoring/intraday_opportunity_scores.csv`
- `memory/intraday_opportunity_scoring/intraday_opportunity_decisions.csv`
- `memory/intraday_opportunity_scoring/intraday_opportunity_virtual_trader_decisions.csv`

## What it validates

- Opportunity score bands
- False-entry risk caps
- Reward/risk minimums
- Timing-quality minimums
- Calibrated virtual trader behavior
- PnL improvement versus the raw opportunity scoring layer

## Outputs

- `opportunity_filter_threshold_sweep.csv`
- `opportunity_score_band_attribution.csv`
- `calibrated_opportunity_filter_decisions.csv`
- `calibrated_opportunity_virtual_trader_decisions.csv`
- `opportunity_filter_quality_summary.csv`
- `opportunity_filter_validation_report.json`

## Decision

The step returns READY only if the calibrated filter improves over the source opportunity layer, keeps enough virtual entries, reduces broad over-approval, and does not remain negative after calibration.

No real orders, no account access, no private exchange calls, and no live trading are created or enabled.


## r1 Calibration Guard

This revision prevents the calibration engine from selecting a zero-entry / flat no-trade configuration as the best threshold set. Selection now requires a minimum number of virtual entries and approved opportunities; if none qualify, the fallback deliberately selects the most active configuration so the failure is visible instead of hidden behind zero PnL.
