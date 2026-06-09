# CleanFull v0.45.6.11-r7 — Institutional Composite Score Engine

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step implements the user's specified Composite Score architecture exactly:

1. **Orthogonal Dimensions**
   - Momentum
   - Volume/Liquidity
   - Volatility
   - Inertia/Trend

2. **Normalization / Z-Scoring**

   `Z_i = (x_i - rolling_mean(window)) / rolling_std(window)`

3. **Dynamic Weighting Matrix**

   The weights are conditioned by the Market State Engine. Examples:
   - Volatile Breakout: volume/liquidity and volatility dominate.
   - Quiet Trend: momentum and inertia dominate.
   - Mean Reverting / Quiet Range: momentum/extremity dominates.
   - Choppy Random Walk: kill switch weights are zero.

4. **Aggregation**

   `Composite_Score = Σ(W_i,state * Z_i)` with `ΣW_i = 1.0`.

5. **Sigmoid Squeeze**

   `Final_Score = 100 / (1 + exp(-Composite_Score))`

6. **Robustness Checks**
   - Rolling percentile thresholds rather than static 50/85 thresholds.
   - Walk-forward degradation gate.
   - Monte Carlo noise injection gate.
   - No real orders, no exchange calls, no live trading.

Run:

```powershell
python tools\audit_institutional_composite_score_engine.py
python -m unittest tests.test_institutional_composite_score_engine_static
python -u -m research.institutional_composite_score_engine --dynamic-zone-input-dir memory\true_dynamic_zone_entry_engine --opportunity-input-dir memory\mfe_mae_opportunity_scorer --output-dir memory\institutional_composite_score_engine --overwrite --progress
```
