
# r48.4-r1 Adaptive Entry Intelligence MTF — Real Walk-Forward Repair

## Purpose

r48.4-r1 repairs the original r48.4 acceptance weakness. The original walk-forward summary was a deterministic proxy derived from entry score. This version uses real time-based walk-forward validation:

- Train window: 1000 one-hour bars.
- Test window: 250 one-hour bars.
- Minimum windows: 6.
- Threshold sweep is performed only on train data.
- OOS win rate, RR, and false signal rate are computed from future candle paths in the test window.
- XGBoost is still not created.
- Entry signals remain non-publishable.
- No sizing, no orders, and no activation are created.

## Core Components

1. Range Position Score.
2. Momentum Confirmation.
3. Hurst-Weighted Signal Strength.
4. Volume Participation Quality.
5. Multi-Timeframe Entry Score.
6. Regime-specific logic.
7. 15m LIMIT timing.
8. Structure-based SL/TP.
9. Real time-based walk-forward validation.

## Explicit Repair

The following fields must be present in the r48.4 report:

```text
real_walk_forward_used=True
wf_time_based_split_used=True
wf_threshold_optimization_used=True
wf_oos_outcomes_from_future_bars=True
wf_formula_proxy_used=False
```

## Safety Boundaries

r48.4-r1 does not create live or paper orders. It does not change NAV, does not publish a trade signal, does not introduce XGBoost, and does not activate runtime routes.
