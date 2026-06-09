# CleanFull v0.45.5.0 — Adaptive Strategy Selector Mega-Pack

Scope:

- Real Data Only
- Virtual Trader Only
- No Real Money Execution
- Built directly on the approved Market State Engine outputs from `memory/market_state_engine`

## Purpose

The Market State Engine identifies the market environment. This selector decides which strategy family is allowed in that environment and sends only virtual candidates to the virtual trader.

## State-to-strategy mapping

| Market State | Primary Strategy | Behavior |
|---|---|---|
| QUIET_BULL | TREND_FOLLOWING_LONG | Follow quiet bullish persistence |
| VOLATILE_BULL | BREAKOUT_MOMENTUM_LONG | Use breakout/momentum expansion |
| QUIET_BEAR | SHORT_TREND_FOLLOWING | Use virtual short trend bias |
| VOLATILE_BEAR | PANIC_SHORT_DEFENSE | Use reduced-size panic defense with fast exit |
| QUIET_RANGE | MEAN_REVERSION | Use range/mean-reversion logic |
| CHOPPY_RANDOM_WALK | NONE | Kill switch, no strategy allowed |

## Required inputs

The selector requires the previous MSE step outputs:

- `market_state_engine_report.json`
- `market_state_timeline.csv`
- `market_state_features.csv`
- `permission_matrix_decisions.csv`
- `exit_intelligence_directives.csv`
- `position_sizing_directives.csv`

The source MSE report must say:

- `mse_decision=MARKET_STATE_ENGINE_READY_FOR_STRATEGY_SELECTOR_REVIEW`
- `real_data_only=true`
- `fallback_used=false`
- `proxy_models_used=false`

## Outputs

- `strategy_permission_matrix.csv`
- `adaptive_strategy_selector_decisions.csv`
- `adaptive_strategy_virtual_trader_decisions.csv`
- `adaptive_strategy_quality_summary.csv`
- `adaptive_strategy_selector_report.json`

## Run

```powershell
python tools\audit_adaptive_strategy_selector.py
python -m unittest tests\test_adaptive_strategy_selector_static.py
python -u -m research.adaptive_strategy_selector_engine --mse-input-dir memory\market_state_engine --output-dir memory\adaptive_strategy_selector --overwrite --progress
```

## Decision outputs

Successful run:

```text
selector_status=ADAPTIVE_STRATEGY_SELECTOR_COMPLETED
selector_decision=ADAPTIVE_STRATEGY_SELECTOR_READY_FOR_OPPORTUNITY_SCORING_REVIEW
```

Held run:

```text
selector_decision=ADAPTIVE_STRATEGY_SELECTOR_HELD_FOR_SELECTOR_RECALIBRATION
```

Possible blockers:

- `NO_SELECTOR_VIRTUAL_CANDIDATES`
- `SELECTOR_CANDIDATES_NOT_ENTERED_BY_VIRTUAL_TRADER`
- `NO_CANDIDATE_STRATEGY_DIVERSITY`
