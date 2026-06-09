# CleanFull v0.45.6.6-r2 — Professional Dynamic Threshold Engine

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This version implements the requested professional dynamic threshold design without using fixed trading thresholds.
Manual values are limited to optimizer guardrails and search spaces.

## Implemented layers

1. **Volatility-Adjusted Threshold**
   - rolling mean price
   - rolling sigma price
   - current volatility from GARCH/ATR feature
   - price Z-score
   - `Threshold_Price = rolling_mean_price +/- (AI_learned_K * sigma_dynamic)`

2. **AI-Learned K**
   - `K` is not a fixed state map.
   - Strategy-state cells are optimized on training data.
   - An `xgboost.XGBRegressor` learns the candle-level K multiplier from market state, strategy, symbol, timeframe, probability, volatility, Z-score, drawdown, and opportunity quality features.

3. **AI Confidence Threshold**
   - Uses XGBoost probability/confidence from the MSE timeline.
   - Confidence thresholds are optimized per learnable strategy-state cell.
   - Final execution requires `xgb_probability >= final_dynamic_threshold`.

4. **Equity Curve Feedback Loop**
   - Tracks current equity and peak equity from virtual opportunity performance.
   - Computes `Penalty = max(0, (Peak_Equity - Current_Equity) / Peak_Equity)`.
   - Adds an optimized drawdown penalty to the final threshold.

5. **Optimized Weights**
   - Weight sets for volatility, Z-score, drawdown, false-entry risk, reward/risk, and timing are selected by validation objective.
   - The selected weights are recorded in `professional_dynamic_threshold_optimized_weights.csv`.

6. **Do-No-Harm Baseline Protection**
   - The dynamic threshold is not considered ready unless it beats the Edge Disable Matrix baseline.

## Outputs

- `professional_dynamic_threshold_ai_learned_k.csv`
- `professional_dynamic_threshold_optimized_weights.csv`
- `professional_dynamic_thresholds.csv`
- `professional_dynamic_threshold_decisions.csv`
- `professional_dynamic_threshold_virtual_trader_decisions.csv`
- `professional_dynamic_threshold_equity_feedback.csv`
- `professional_dynamic_threshold_comparison_summary.csv`
- `professional_dynamic_threshold_report.json`
