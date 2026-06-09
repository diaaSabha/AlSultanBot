# CleanFull v0.45.6.0-r2 — Intraday Opportunity Scoring Engine

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step consumes the approved outputs from:

- `memory/market_state_engine`
- `memory/adaptive_strategy_selector`

It does not rebuild the Market State Engine and does not bypass the Adaptive Strategy Selector. Its purpose is to block weak entries even when a strategy is allowed.

## Score Components

The engine creates the following score components for every candle-level selector record:

- `setup_quality_score`
- `entry_quality_score`
- `volatility_quality_score`
- `liquidity_quality_score`
- `false_entry_risk_score`
- `reward_risk_score`
- `timing_quality_score`
- `opportunity_score`

## Decision Flow

```text
Market State Engine
    -> Adaptive Strategy Selector
    -> Intraday Opportunity Scoring
    -> Opportunity Virtual Trader
```

The Opportunity Virtual Trader can only enter if:

1. The selector produced `SELECTOR_VIRTUAL_CANDIDATE`.
2. The market state is not `CHOPPY_RANDOM_WALK`.
3. The opportunity score exceeds the required threshold for the selected strategy.
4. The false-entry risk score is below the rejection threshold.

## Outputs

Outputs are written to `memory/intraday_opportunity_scoring`:

- `intraday_opportunity_scores.csv`
- `intraday_opportunity_decisions.csv`
- `intraday_opportunity_virtual_trader_decisions.csv`
- `intraday_opportunity_quality_summary.csv`
- `intraday_opportunity_scoring_report.json`

## Safety Boundary

This step creates no real orders, no signed exchange requests, and no live trading execution. It only creates virtual decisions.


## v0.45.6.0-r2 Fix

Merges `adaptive_strategy_virtual_trader_decisions.csv` into the opportunity scoring input so approved opportunities inherit the selector virtual size multiplier. This prevents approved opportunities from being blocked by size=0 when the selector layer had already produced valid virtual sizing.
