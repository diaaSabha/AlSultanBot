Mega Step r48.1-r1 — Dynamic Regime Classifier + State Stability Coverage Bridge Repair
AlSultanBot CleanFull v0.45.7.48-r48.1

Purpose:
Build the first functional Market Brain layer: regime detection and state stability.

What it implements:
- 3 timeframe input contract: 15m, 1h, 4h
- 5 required metrics: Hurst, ATR ratio, volume z-score, ADX/DI, price structure
- State stability: minimum run length, flip rate, confidence, transition confirmation
- MTF agreement: final state can become UNCLEAR when timeframes conflict
- Diagnostics CSV/JSON outputs

What it does not implement:
- No entry signal
- No Kelly
- No sizing
- No XGBoost
- No order request
- No live trading
- No direct internet fetch in the classifier

PowerShell validation commands:
python tools/audit_r48_1_dynamic_regime_classifier_state_stability.py
python -m unittest tests.test_dynamic_regime_classifier_state_stability
python -u -m data.dynamic_regime_classifier_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

Expected smoke decision:
r48_1_decision=DYNAMIC_REGIME_CLASSIFIER_READY_FOR_FEATURE_DRIFT_REVIEW
r48_1_passed=True


r48.1-r1 repair notes:
- Adds diversified fixture coverage for TREND_BULL, RANGE, CHAOS, BREAKOUT_IMMINENT, and UNCLEAR conflict paths.
- Adds snapshot_from_timeline_row() to convert classifier timeline rows into RegimeSnapshot contracts for downstream r48.2 consumption.
- Keeps the module public-data-only and creates no entry, XGBoost, sizing, order, or activation path.
