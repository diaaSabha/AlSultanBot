# r48.9-r10-r1 — Information-Bar Candidate Replay Validation

## Scope

This step validates whether the five r48.9-r9-r1 information-bar geometry candidates have post-cost replay edge.

It does **not** discover new symbols, retune thresholds, change entry/exit logic, train XGBoost, publish runtime parameters, create orders, or start paper/live trading.

## Inputs

Required source artifacts:

```text
memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_report.json
memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv
memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv
```

## Candidate Scope

The replay scope is exactly five candidates from r9-r1:

```text
ADAUSDT / dollar_imbalance
ADAUSDT / volume_imbalance
ADAUSDT / tick_imbalance
LINKUSDT / volume_imbalance
LINKUSDT / dollar_imbalance
```

The module enforces `EXPECTED_CANDIDATE_COUNT = 5`. Any missing candidate, duplicate candidate, unsupported bar type, or expanded candidate blocks the step.

## Replay Logic

Replay is causal and event-time only:

1. The signal is read from a closed candidate information bar.
2. Direction is derived from the matching signed imbalance field:
   - `dollar_imbalance` -> `signed_dollar_imbalance`
   - `volume_imbalance` -> `signed_volume_imbalance`
   - `tick_imbalance` -> `signed_tick_imbalance`
3. Entry happens only at the next information bar open.
4. Stop distance, target reward R, effective risk, and post-cost R are consumed from r9 geometry columns.
5. The fixed replay horizon is three information bars.
6. If stop and take-profit are both touched in the same event bar, the replay assumes stop-first conservatively.

## Post-Cost Accounting

The replay uses:

```text
net_r = gross_r - tca_adjusted_cost_r_review_only
```

If the TCA-adjusted cost column is unavailable, the replay falls back only to the r9 geometry `cost_r`; this is not a new TCA model and is not runtime tuning.

## Pass Gates

A candidate passes only if:

```text
replay_trade_count >= 30
post_cost_win_rate_percent >= candidate_break_even_win_rate_percent
post_cost_profit_factor >= 1.05
post_cost_expectancy_r > 0
post_cost_max_drawdown_r <= 8R
```

The step passes only if at least one of the five candidates passes all post-cost replay gates.

## Outputs

```text
memory/information_bar_candidate_replay_validation/r48_9_r10_information_bar_candidate_replay_report.json
memory/information_bar_candidate_replay_validation/r48_9_r10_candidate_replay_trades.csv
memory/information_bar_candidate_replay_validation/r48_9_r10_candidate_replay_summary.csv
memory/information_bar_candidate_replay_validation/r48_9_r10_candidate_scope_contract.csv
memory/information_bar_candidate_replay_validation/r48_9_r10_replay_integrity_audit.csv
```

## Governance

All remain false:

```text
private_endpoint_used
signed_request_used
account_endpoint_used
order_endpoint_used
paper_order_created
real_order_created
paper_trading_started
live_trading
runtime_parameters_published
entry_logic_changed
exit_logic_changed
xgb_retrained
sizing_modified
symbol_filtering_changed
```


Hotfix r1: narrows numeric risk-geometry source validation to replayable warmup-complete candidate rows only; non-candidate/non-warmup ATR warmup gaps no longer block replay integrity. No parameter tuning, no entry/exit logic change.
