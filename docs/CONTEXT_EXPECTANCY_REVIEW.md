# CleanFull v0.45.4.2 — Context Expectancy Review / Filter Quality Attribution

This step consumes the approved v0.45.3.5 contextual filtered events and measures whether the accepted context events are actually higher quality than the rejected events.

It is not a strategy runtime, not a backtest engine, and not an execution module.

## Inputs

- `memory/contextual_trigger_filter_smoke/LOCAL-CLEANFULL-4535-CONTEXTUAL-TRIGGER-FILTER/contextual_trigger_filtered_events.csv`

## Outputs

- `context_expectancy_review_report.json`
- `context_expectancy_accepted_vs_rejected.csv`
- `context_family_quality_attribution.csv`
- `context_symbol_timeframe_family_quality.csv`
- `context_filter_decision_map.csv`

## Review Questions

1. Are accepted context events better than rejected events?
2. Which context families add value?
3. Which symbol × timeframe × family combinations are worth keeping?
4. Which filters must be recalibrated before any walk-forward validation?

## Boundaries

No runtime, no strategy router, no backtest engine, no network, no API key, no private endpoints, no signed requests, no orders, no paper fills, no live trading, no ML, no Kelly, and no leverage execution.
