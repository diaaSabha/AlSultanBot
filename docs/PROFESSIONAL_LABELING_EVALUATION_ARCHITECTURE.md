# CleanFull v0.45.3.3 — Professional Labeling & Evaluation Architecture / No Runtime

## Purpose

This step replaces the simplistic condition-labeling mindset with a professional event-labeling and evaluation architecture. It is architecture-only. It does not create a strategy runtime, backtest runtime, order path, PaperBroker fill, ML model, EV engine, Kelly sizing, or leverage execution.

## Why this exists

The earlier clean condition labeler was intentionally simple and proved that the project structure was clean, but it was not sufficient for professional trading research. It could classify all windows as `CHAOS_OR_UNCLEAR`, which showed that market-condition tagging alone is not the same as event labeling.

A professional labeling system must separate these concepts:

1. Market condition label: what kind of market is present now.
2. Context filter: whether a raw trigger is even allowed in that context.
3. Event outcome label: what would have happened after entry under a realistic exit policy.
4. Evaluation metric: whether the labeled events have economic value after fees, slippage, coverage, drawdown, and stability checks.

## Required pipeline

```text
market condition
  -> context filter
  -> trigger candidate
  -> ATR-adaptive triple barrier event label
  -> cost/slippage hurdle rate
  -> expectancy evaluation
  -> symbol x timeframe x variant matrix
```

## Component 1 — Triple Barrier Event Labeling Policy

Fixed-horizon exits are not accepted as the primary professional label. The architecture requires a triple-barrier policy:

- Upper barrier: ATR-adaptive take-profit.
- Lower barrier: ATR-adaptive stop-loss.
- Vertical barrier: maximum holding bars.
- Entry policy: next-bar open after signal close to avoid lookahead.
- First-touch policy: first barrier hit decides the label.
- Ambiguous candle policy: conservative stop-first or explicit review flag.

The barrier check must not reward impossible intrabar knowledge. Entry-bar handling must be explicit and conservative.

## Component 2 — Contextual Trigger Filter Policy

Raw triggers are not accepted blindly.

- Wick rejection requires a liquidity sweep or statistical deviation context.
- Breakout requires compression/structure context and volume confirmation.
- Compression requires pre-breakout ATR/Bollinger contraction followed by expansion evidence.
- Range mean reversion requires confirmed range, separated boundary touches, and no breakout pressure.

## Component 3 — Cross-Sectional Ranking Policy

Relative strength and top-gainer logic must be timestamp-aligned across all symbols. A symbol is not considered strong just because it rose. It must outperform the market basket at the same timestamp.

Required concept:

```text
z_score = (symbol_return - market_mean_return) / market_return_std
```

The contract requires a minimum number of symbols at the timestamp and a configurable z-score threshold.

## Component 4 — Hurdle Rate Policy

Fees, slippage, and spread must be treated as a labeling hurdle, not only as an after-the-fact deduction.

A gross-positive trade that does not clear the cost hurdle is not a good trade. It must be labeled as not tradable or failed according to the research configuration.

## Component 5 — Expectancy Evaluation Policy

Zero-trade or low-sample variants cannot win. The primary selection logic must use expectancy and risk-adjusted stability, not total net PnL alone.

Required evaluation dimensions:

- Minimum sample size.
- Win rate.
- Average win.
- Average loss.
- Expectancy.
- Profit factor.
- Maximum drawdown.
- Fee survival.
- Stability across windows.
- Symbol × timeframe × variant granularity.

## Component 6 — Measurement Integrity

The architecture disallows:

- Primary-result-scaled benchmarks.
- Fixture data unlocking real-data review.
- Zero-trade winners.
- Active-window-only denominators that hide no-signal windows.
- Reporting only aggregate averages across unrelated symbols/timeframes.

## Current governance decision

This step allows only architecture validation. It does not unlock condition-gated trigger smoke by itself. The next implementation step must be a professional labeler smoke that implements only the smallest slice needed to validate one concept at a time.
