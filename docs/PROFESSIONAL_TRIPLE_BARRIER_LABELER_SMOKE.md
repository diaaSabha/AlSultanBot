# CleanFull v0.45.3.5 — Professional Triple Barrier Labeler Smoke / No Strategy Runtime

This step implements the first runtime-safe piece of the approved Professional Labeling & Evaluation Architecture. It labels uniformly sampled research events with an ATR-adaptive triple barrier. It does **not** run strategy triggers, strategy routing, backtests, orders, paper execution, live trading, ML, EV, Kelly, or leverage.

## Policies

- Entry policy: `NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE`.
- Upper barrier: ATR-adaptive take profit.
- Lower barrier: ATR-adaptive stop loss.
- Vertical barrier: max holding bars by timeframe.
- Ambiguous touch policy: `CONSERVATIVE_STOP_FIRST_AND_FLAG_FOR_REVIEW`.
- Cost hurdle: 20 bps round trip plus 5 bps minimum extra edge, so required net hurdle is 25 bps.
- Sub-hurdle gross-positive events are failures.
- Event source: uniform research event grid, not strategy triggers.
- Reporting granularity: symbol × timeframe × direction.

## Command

```powershell
python -u -m research.professional_triple_barrier_labeler --overwrite --progress --smoke
```

## Decision rule

This step only confirms that professional event labeling works on real local Binance historical data. It does not approve any trading strategy. The next step may only be a contextual trigger filter smoke if label coverage and label distribution are usable.
