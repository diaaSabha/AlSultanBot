# CleanFull v0.45.6.11-r6-r1 — Institutional Robust Rule Framework

Scope: Real Data Only, Virtual Trader Only, No Real Money Execution.

This step follows the user-provided institutional redesign literally:

1. **Zero-Based Parameter Assessment**
   No static retail thresholds are accepted as trading rules. Static examples like RSI 30, MA 200, fixed OpScore 50/85, or symbol-specific deletes are rejected unless replaced by rolling percentiles or z-score distributions.

2. **Asset-Light Logic / Degrees of Freedom Control**
   Multiple conditions are compressed into one institutional composite index:

   `Composite_Score = W1*Momentum_Z + W2*Volatility_Z + W3*Volume_Z + W4*MFE_Efficiency_Z + W5*Range_Position_Z + W6*Structural_RR_Z`

3. **Regime-Conditioned Rules**
   Thresholds are conditioned by `engine_market_state`. Choppy regimes are kill-switch regimes. Mean-reversion regimes require stronger extremity than quiet trend regimes.

4. **Walk-Forward Optimization**
   The framework selects rolling-percentile thresholds on prior windows and validates on the next OOS window. If OOS degradation exceeds 40%, the rule is rejected.

5. **Monte Carlo Noise Injection**
   Small noise is injected into composite features and selected-trade PnL to identify fragile, curve-fit rules.

Outputs are research diagnostics only. No execution orders are created.


## r6-r1 Runtime Fix

Normalizes `entry_id` to an opaque string key before merging Dynamic Zone trades with MFE/MAE opportunity scores. This prevents pandas `int64` vs `object` merge failures while preserving the zero-based, regime-conditioned robust rule logic.
