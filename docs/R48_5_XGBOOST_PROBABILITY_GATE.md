
# r48.5 — XGBoost Probability Gate

This step adds a probability gate after r48.4-r1 Adaptive Entry Intelligence MTF.
It estimates calibrated success probability for candidate contexts without
publishing an entry signal or touching sizing/order/runtime activation paths.

## Core design

- Rolling pre-entry feature matrix only.
- No absolute price level, no calendar datetime, no future_return feature.
- Triple Barrier labels with ATR-based TP/SL and timeout neutral label.
- Expanding time-based walk-forward only.
- No random split.
- Purge and embargo are applied around each test segment.
- Conservative XGBoost parameters are defined in `XGB_BASE_PARAMS`.
- Platt scaling is applied when calibration data contains both classes.
- Half-Kelly is diagnostic only and is not connected to the sizing engine.
- Feature importance and SHAP-compatible contribution columns are written for explainability.

## Outputs

- `memory/xgboost_probability_gate/r48_5_xgb_predictions.csv`
- `memory/xgboost_probability_gate/r48_5_walk_forward_xgb.csv`
- `memory/xgboost_probability_gate/r48_5_feature_importance.csv`
- `memory/xgboost_probability_gate/r48_5_calibration_report.csv`
- `memory/xgboost_probability_gate/r48_5_xgb_report.json`

## Hard boundaries

- No orders.
- No NAV mutation.
- No sizing integration.
- No Online Learning. That is r48.6.
- No random split.
- No future features.
- No publishable XGB signal.
