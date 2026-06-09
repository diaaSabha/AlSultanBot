# CleanFull v0.45.6.4 — Expanded Replay Coverage Validation

This step expands the replay sample before further exit or strategy redesign work.
It does not create a new trading strategy and does not optimize leverage. It checks whether the prior negative edge was caused by a narrow ADAUSDT-only sample or by the current logic itself.

## Scope

- Real Data Only
- Virtual Trader Only
- No Real Money Execution
- No real orders
- No live trading
- No API key requirement
- No synthetic data creation

## Pipeline

```text
Real Binance historical candles
→ prepared_real_data_sample
→ Professional Market State Engine
→ Adaptive Strategy Selector
→ Intraday Opportunity Scoring
→ Strategy-State Edge Attribution
→ Expanded Coverage Decision
```

## Outputs

```text
memory/expanded_replay_coverage_validation/expanded_source_sample_manifest.csv
memory/expanded_replay_coverage_validation/expanded_replay_coverage_summary.csv
memory/expanded_replay_coverage_validation/expanded_market_state_distribution.csv
memory/expanded_replay_coverage_validation/expanded_strategy_state_edge_attribution.csv
memory/expanded_replay_coverage_validation/expanded_strategy_state_disable_matrix.csv
memory/expanded_replay_coverage_validation/expanded_replay_coverage_validation_report.json
```

The engine also creates subdirectories for the complete replay stages:

```text
mse/
adaptive_strategy_selector/
intraday_opportunity_scoring/
strategy_state_edge_attribution/
```

## Decision meanings

- `EXPANDED_REPLAY_COVERAGE_READY_FOR_DYNAMIC_THRESHOLD_REVALIDATION`: at least one enabled edge cell exists after expanded coverage.
- `EXPANDED_REPLAY_COVERAGE_READY_FOR_EXIT_RR_OPTIMIZATION`: no enabled cell yet, but near-edge cells exist, so exit/R:R work should come first.
- `EXPANDED_REPLAY_COVERAGE_READY_FOR_STRATEGY_HYPOTHESIS_REDESIGN`: expanded coverage did not reveal viable or near-edge cells.
- `EXPANDED_REPLAY_COVERAGE_HELD_FOR_MORE_REAL_DATA_COVERAGE`: the sample was still too small.
- `EXPANDED_REPLAY_COVERAGE_HELD_FOR_PIPELINE_RECALIBRATION`: one of the replay stages did not reach the expected ready decision.
