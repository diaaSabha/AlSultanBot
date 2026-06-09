# r48.3 — No-Trade Intelligence Core

## Scope

This step creates a standalone no-trade decision layer. It consumes `RegimeSnapshot`-like and `DriftSnapshot`-like inputs from r48.1-r1 and r48.2-r1. It returns a documented `NoTradeDecision` with a primary reason, all contributing reasons, per-layer gate statuses, and a final size multiplier for downstream layers.

## Implemented layers

1. Regime-Based Gate
2. Drift-Aware Gate
3. MTF Alignment Gate
4. Statistical Edge Gate
5. Session & Liquidity Timing Gate
6. Portfolio-Level Gate
7. Drawdown-Adaptive Gate

## Reason taxonomy

`NoTradeReason` includes regime, drift, MTF, edge, portfolio, drawdown, session, and system reasons:

- `CHAOS_REGIME`
- `LOW_LIQUIDITY_REGIME`
- `BREAKOUT_IMMINENT_WAIT`
- `UNCLEAR_REGIME_CONFLICT`
- `LOW_REGIME_CONFIDENCE`
- `SEVERE_DRIFT_MODEL_INVALID`
- `MILD_DRIFT_HALF_SIZE`
- `WEAK_MTF_ALIGNMENT`
- `DIRECTION_AGAINST_4H`
- `KELLY_NON_POSITIVE`
- `EV_BELOW_BREAKEVEN`
- `WIN_RATE_BELOW_GATE`
- `PORTFOLIO_RISK_LIMIT`
- `REGIME_CONCENTRATION_LIMIT`
- `MAX_CONCURRENT_POSITIONS`
- `DRAWDOWN_HALT`
- `CONSECUTIVE_LOSS_HALT`
- `DEAD_ZONE_SESSION`
- `NEWS_BLACKOUT`
- `REFERENCE_NOT_BUILT`
- `INSUFFICIENT_BARS`
- `CLASSIFIER_NOT_READY`

## Outputs

The smoke runner writes:

- `r48_3_no_trade_decisions.csv`
- `r48_3_reason_summary.csv`
- `r48_3_layer_summary.csv`
- `r48_3_no_trade_analytics.json`
- `r48_3_no_trade_intelligence_report.json`

## Boundaries

This step does not create entry signals, XGBoost models, real sizing, orders, direct network calls, or activation paths.

## Next step

If r48.3 passes, the next layer is:

`r48.4 — Adaptive Entry Intelligence MTF`
