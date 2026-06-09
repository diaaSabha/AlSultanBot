
# r48.9-r7 — Institutional ATR Risk Geometry Integration Diagnostic

Version: `0.45.7.48-r48.9-r7`

## Purpose

This is a diagnostic-only integration step. It consumes the approved r48.9-r6-r1 institutional ATR artifacts from local `memory` and recalculates:

- raw ATR risk percentage,
- effective risk after the current risk floor,
- `cost_r`,
- break-even win-rate,
- floor activation.

It compares three ATR modes:

1. `legacy_simple_hl` — old diagnostic baseline: rolling high-low ATR, no gaps, no capping.
2. `institutional_rma` — r48.9-r6-r1 institutional True Range + capping + Wilder/RMA ATR.
3. `institutional_adaptive` — r48.9-r6-r1 adaptive ATR with volatility state hysteresis.

## Strict exclusions

No runtime publish, no orders, no paper start, no parameter tuning, no entry change, no exit change, no XGBoost change, no sizing change, no symbol filtering change.

## Inputs

Default local-memory inputs:

- `memory/institutional_atr_engine_hardening/r48_9_r6_r1_institutional_atr_hardening_report.json`
- `memory/institutional_atr_engine_hardening/r48_9_r6_r1_source_live_public_candles.csv`

r48.9-r7 does not fetch Binance. It reuses the r48.9-r6-r1 live public data evidence already saved locally.

## Commands

```powershell
python tools\audit_r48_9_r7_institutional_atr_risk_geometry.py
python -m unittest tests.test_institutional_atr_risk_geometry_integration_r48
python -u -m data.institutional_atr_risk_geometry_integration_r48_diagnostic --overwrite-output --progress
```

Then send back:

```powershell
Get-Content memory\institutional_atr_risk_geometry_integration_diagnostic\r48_9_r7_atr_risk_geometry_report.json
Get-Content memory\institutional_atr_risk_geometry_integration_diagnostic\r48_9_r7_atr_risk_geometry_summary.csv
Get-Content memory\institutional_atr_risk_geometry_integration_diagnostic\r48_9_r7_atr_mode_comparison.csv
```

## Outputs

- `memory/institutional_atr_risk_geometry_integration_diagnostic/r48_9_r7_atr_risk_geometry_report.json`
- `memory/institutional_atr_risk_geometry_integration_diagnostic/r48_9_r7_atr_risk_geometry_rows.csv`
- `memory/institutional_atr_risk_geometry_integration_diagnostic/r48_9_r7_atr_risk_geometry_summary.csv`
- `memory/institutional_atr_risk_geometry_integration_diagnostic/r48_9_r7_atr_mode_comparison.csv`

## Gate interpretation

`r48_9_r7_diagnostic_passed=True` means the diagnostic integration ran and safety contracts stayed locked.

`r48_9_r7_ready_for_replay_validation_review=True` means the diagnostic found a narrow candidate for a later replay-validation step. It still does not approve runtime, paper start, or trading.
