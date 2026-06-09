# CleanFull v0.45.4.2 — Adaptive Market Intelligence Report Reader + Decision Explainability Review

This step reads the outputs of CleanFull v0.45.4.0 and creates a human-readable decision explainability layer.

It does not create strategy runtime. It does not perform paper trading. It does not submit orders. It does not use network access or private exchange endpoints.

## Source outputs

The step expects the following directory:

```text
data source: memory/adaptive_market_intelligence_mega_step/LOCAL-CLEANFULL-4540-ADAPTIVE-MARKET-INTELLIGENCE-MEGA-STEP
```

Required files:

```text
adaptive_market_intelligence_report.json
canonical_dataset_manifest.csv
market_state_timeseries.csv
strategy_family_library.csv
adaptive_strategy_candidate_events.csv
strategy_regime_performance_matrix.csv
adaptive_selector_decisions.csv
online_strategy_health_monitor.csv
risk_leverage_governor_review.csv
recalibration_loop_plan.csv
```

## Review questions

The reader answers:

```text
Which strategy-regime cells were allowed?
Which cells were disabled?
Why were they disabled?
Which cells remain healthy?
What did the risk/leverage governor recommend for review only?
Which cells require recalibration?
Is the foundation ready for market-state labeler review?
```

## Outputs

```text
adaptive_market_intelligence_explainability_report.json
explainability_allowed_cells.csv
explainability_disabled_cells.csv
explainability_decision_matrix.csv
explainability_disabled_reason_summary.csv
explainability_market_state_summary.csv
explainability_recalibration_summary.csv
explainability_integrity_checks.csv
```

## Governance

All runtime paths remain disabled:

```text
strategy_runtime_enabled=False
paper_trading_enabled=False
real_order_request_created=False
live_trading_enabled=False
network_used=False
```
