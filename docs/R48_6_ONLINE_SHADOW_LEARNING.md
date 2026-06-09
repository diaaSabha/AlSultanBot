
# r48.6 — Online Shadow Learning

This step adds the shadow-only feedback loop after r48.5 XGBoost Probability Gate.

## Scope

- Consumes only closed `TradeOutcome` records.
- Updates EMA-based `RegimeBelief` per `Regime x Direction`.
- Computes Information Ratio from realized R multiples.
- Emits alerts when edge quality collapses, belief drifts from XGBoost prior, Kelly turns weak, or losses cluster.
- May create advisory `RecalibrationRequest` requiring operator approval.
- Exports `ShadowLearningSnapshot` for future pipeline consumption.

## Outputs

- `r48_6_shadow_learning_store.json`
- `r48_6_trade_outcomes.csv`
- `r48_6_belief_timeline.csv`
- `r48_6_regime_insights.csv`
- `r48_6_alerts.csv`
- `r48_6_shadow_report.json`

## Non-scope

- No order creation.
- No position size modification.
- No paper or live trading effect.
- No automatic XGBoost retraining.
- No gradient descent or backpropagation.
- No mutation of RegimeSnapshot or DriftSnapshot.
