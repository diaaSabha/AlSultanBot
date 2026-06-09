# CleanFull v0.45.4.2 — Adaptive Market Intelligence Mega-Step

This mega-step replaces fixed-rule threshold chasing with a research-only adaptive market intelligence foundation.

## Layers included

1. Canonical Data Resolver
2. Market State Engine
3. Strategy Family Library
4. Strategy × Regime Performance Matrix
5. Adaptive Selector
6. Online Health Monitor
7. Risk / Leverage Governor
8. Recalibration Loop

## Governance

This is not strategy runtime. It does not create orders, paper orders, live signals, exchange requests, private endpoint requests, or leverage execution. The risk/leverage governor is review-only and produces risk multipliers for later review.

## Canonical dataset rule

The resolver reads only:

```text
data/binance/historical/step45_1_r2_3year_expansion/LOCAL-STEP45-1-R2-BINANCE-PUBLIC-HISTORICAL-3Y-EXPANSION
```

UNIT, fixture, audit fixture, and root-contaminated files are rejected.

## Outputs

- adaptive_market_intelligence_report.json
- canonical_dataset_manifest.csv
- market_state_timeseries.csv
- strategy_family_library.csv
- adaptive_strategy_candidate_events.csv
- strategy_regime_performance_matrix.csv
- adaptive_selector_decisions.csv
- online_strategy_health_monitor.csv
- risk_leverage_governor_review.csv
- recalibration_loop_plan.csv

## Decision rule

The step is complete when all eight layers are generated from canonical real Binance public historical data. Passing this step does not allow strategy runtime or paper trading.
