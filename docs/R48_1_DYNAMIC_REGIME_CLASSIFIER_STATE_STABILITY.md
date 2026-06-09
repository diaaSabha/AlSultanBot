# r48.1-r1 — Dynamic Regime Classifier + State Stability Coverage Bridge Repair

This Mega Step builds the first functional Market Brain layer after r48.0.
It answers one question only: **what market environment are we in now?**

It does not create entry signals, probability gates, position sizes, private
connectivity, order requests, or runtime changes.

## Scope

r48.1 implements:

1. Three-timeframe inputs: `15m`, `1h`, and `4h`.
2. Five required metrics:
   - Hurst exponent using R/S analysis across multiple windows.
   - ATR ratio: current ATR compared with recent ATR baseline.
   - Volume participation via z-score.
   - ADX / +DI / -DI trend strength.
   - Price structure: `HH+HL`, `LH+LL`, `HH+LL`, `LH+HL`, or `FLAT`.
3. Market states:
   - `TREND_BULL`
   - `TREND_BEAR`
   - `RANGE`
   - `CHAOS`
   - `LOW_LIQUIDITY`
   - `BREAKOUT_IMMINENT`
   - `UNCLEAR`
   - `UNKNOWN`
4. State stability:
   - Minimum run length per state.
   - Immediate transitions for `CHAOS` and `LOW_LIQUIDITY`.
   - Rolling flip-rate monitor.
   - Confidence label: `HIGH`, `MEDIUM`, `LOW`.
5. Multi-timeframe agreement:
   - Independent classification of 4h, 1h, and 15m.
   - Final state becomes `UNCLEAR` when the three layers conflict.

## Acceptance gates

The default r48.1 smoke must satisfy:

- Average flip rate below 20%.
- Minimum run length respected.
- `CHAOS` share below 15%.
- `LOW_LIQUIDITY` share below 10%.
- `UNCLEAR` share below 20%.
- High-confidence share above 50%.
- Average confidence above 0.55.
- Average MTF agreement above 0.60.

These gates are for classifier stability only. They are not trading performance
claims.

## Outputs

The smoke writes:

- `memory/dynamic_regime_classifier_state_stability/r48_1_regime_timeline.csv`
- `memory/dynamic_regime_classifier_state_stability/r48_1_flip_rate_summary.csv`
- `memory/dynamic_regime_classifier_state_stability/r48_1_state_distribution.csv`
- `memory/dynamic_regime_classifier_state_stability/r48_1_regime_classifier_report.json`

## Commands

```powershell
python tools/audit_r48_1_dynamic_regime_classifier_state_stability.py
python -m unittest tests.test_dynamic_regime_classifier_state_stability
python -u -m data.dynamic_regime_classifier_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests
```

## Next allowed step

Only if r48.1 passes locally, the next step is:

`r48.2 — Feature Drift Detector`



r48.1-r1 repair notes:
- Adds diversified fixture coverage for TREND_BULL, RANGE, CHAOS, BREAKOUT_IMMINENT, and UNCLEAR conflict paths.
- Adds snapshot_from_timeline_row() to convert classifier timeline rows into RegimeSnapshot contracts for downstream r48.2 consumption.
- Keeps the module public-data-only and creates no entry, XGBoost, sizing, order, or activation path.
