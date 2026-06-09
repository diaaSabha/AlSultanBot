# CleanFull v0.45.6.2 — Regime-Aware Dynamic Opportunity Threshold Engine

Purpose: replace one global opportunity threshold with dynamic, cell-aware thresholds based on actual opportunity quality and virtual-trader performance.

This step is **Real Data Only**, **Virtual Trader Only**, and **No Real Money Execution**.

## Inputs

- `memory/intraday_opportunity_scoring/intraday_opportunity_scoring_report.json`
- `memory/intraday_opportunity_scoring/intraday_opportunity_scores.csv`
- `memory/intraday_opportunity_scoring/intraday_opportunity_decisions.csv`
- `memory/intraday_opportunity_scoring/intraday_opportunity_virtual_trader_decisions.csv`

## Dynamic threshold cells

Thresholds are computed per:

- `engine_market_state`
- `selected_strategy`
- `symbol`
- `timeframe`

Manual values are used only as guardrails. They are not the operational trading thresholds.

## Outputs

- `dynamic_threshold_matrix.csv`
- `score_band_performance_by_regime.csv`
- `strategy_state_threshold_attribution.csv`
- `dynamic_threshold_decisions.csv`
- `dynamic_threshold_virtual_trader_decisions.csv`
- `dynamic_threshold_validation_report.json`

## Run

```powershell
python tools\audit_dynamic_opportunity_threshold_engine.py
python -m unittest tests\test_dynamic_opportunity_threshold_static.py
python -u -m research.dynamic_opportunity_threshold_engine --opportunity-input-dir memory\intraday_opportunity_scoring --output-dir memory\dynamic_opportunity_thresholds --overwrite --progress
```

## Decision

- READY only if dynamic thresholds produce positive virtual PnL, enough virtual entries, improvement vs source opportunity scoring, and sufficient positive cell share.
- HELD if the system still needs scoring recalibration or cell-level disabling.
