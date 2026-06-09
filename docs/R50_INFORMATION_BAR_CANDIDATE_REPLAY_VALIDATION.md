# Mega Step r50.0 — Institutional Event-Driven Information-Bar Candidate Replay Validation

## Scope

This package validates the five frozen information-bar candidates using an institutional event-driven replay engine.
It is not a time-series 15m/1h backtester. It ingests event bars from:

```text
memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_information_bars.csv
```

It remains review-only:

```text
No network
No grid search
No threshold tuning
No runtime parameter publish
No private endpoints
No signed requests
No orders
No paper start
```

## Architecture

### 1. Event-Driven Async Bar Ingestion

The module `EventDrivenAsyncBarIngestion` reads information-bar event records asynchronously. It processes each bar as an event record rather than waiting for time candles. If many dollar bars appear inside one second, the engine processes them as many consecutive market decisions.

### 2. OESM Mock Simulator With TCA Integration

The `OESMMockSimulator` records:

```text
decision_price
execution_vwap
ema_slippage_tca_bps
```

TCA slippage is loaded from either:

```text
memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_adaptive_tca_review.csv
memory/institutional_tca_review/r49_tca_cost_model.csv
```

### 3. Strict No-Tuning Gate

The candidate scope is exactly five candidates from r9-r1. The engine blocks or fails if candidate count is not exactly 5, or if grid search / threshold tuning / runtime mutation is enabled.

## Survival Math

Per replayed trade:

```text
PNL_gross = side_adjusted(Price_exit - decision_price) * Size
friction_total = (SizeNotional * BaseFeeBps / 10000) * 2 + (SizeNotional * EMA_slippage_tca_bps / 10000)
PNL_net = PNL_gross - friction_total
```

Per candidate:

```text
cost_drag_percent = (sum(friction_total) / sum(abs(PNL_gross))) * 100
```

Survival gate:

```text
cost_drag_percent < 20%
pnl_net_usd > 0
pnl_gross_usd > 0
```

## Classifications

```text
PASSED_ELIGIBLE
FAILED_KILLED_BY_FRICTION
FAILED_MARGINAL_EDGE
FAILED_NO_DIRECTIONAL_EDGE
```

## Outputs

```text
memory/information_bar_candidate_replay_validation_r50/r50_information_bar_candidate_replay_report.json
memory/information_bar_candidate_replay_validation_r50/r50_candidate_survival_summary.csv
memory/information_bar_candidate_replay_validation_r50/r50_candidate_replay_trades.csv
memory/information_bar_candidate_replay_validation_r50/r50_replay_source_status.csv
memory/information_bar_candidate_replay_validation_r50/r50_replay_integrity_audit.csv
memory/information_bar_candidate_replay_validation_r50/r50_console_surgical_summary.txt
```

## Console Summary

The command prints a surgical console summary with:

```text
r50_status=...
r50_decision=...
--- PIPELINE CONSTRAINTS ---
--- EXECUTION METRICS ---
--- CANDIDATE N (...) ---
--- FINAL VERDICT ---
```

## Pass Decision

If one or more candidates survives the post-cost and cost-drag gates:

```text
r50_decision=STRICT_REPLAY_PASSED_READY_FOR_PAPER_BURN_IN
next_step_allowed=PAPER_RUNTIME_BURN_IN
```

This does not start paper trading. It only allows a future separate burn-in step to be prepared after review.

If no candidates survive:

```text
r50_decision=STRICT_REPLAY_FAILED_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE
next_step_allowed=EDGE_REDESIGN_REQUIRED
```


Hotfix r1: preserves strict five-candidate scope while accepting both full institutional information-bar names (dollar_imbalance/volume_imbalance/tick_imbalance) and legacy short aliases (dollar/volume/tick) in the event-bar source file. No tuning, runtime, order, or paper-start logic changed.


Hotfix r50.0-r3: adds source lineage resolver. It prioritizes r48_9_r8_r1_information_bars.csv but, if that configured source does not contain the frozen r48.9-r9 candidate pairs, it selects r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv and discloses the fallback in the report/source status. No tuning, no order, no runtime changes.
