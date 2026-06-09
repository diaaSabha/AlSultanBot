# r57.0 — AutoEdge LONG Counter-Edge Discovery

Version: `0.45.7.57-r57.0`

## Purpose

This step consumes the approved r56.16 24h paper lifecycle review and searches for a LONG-only counter-edge that can reduce the current portfolio weakness: both existing runtime paper edges are SHORT (`SELL_PAPER`), creating short-delta exposure during bull spikes and short squeezes.

The step is research-only. It does not start the paper pump, does not fetch public market data, does not call private endpoints, does not create paper orders, does not create real orders, and does not activate runtime trading.

## Inputs

Required:

- `memory/auto_edge_discovery_engine_r56/r56_16_24h_paper_lifecycle_observation_review_report.json`
- A directional feature dataset with a LONG-specific label column such as `long_net_r`, `net_r_long`, `long_return_r`, or `best_long_net_r`.

Default dataset lookup order:

1. `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`
2. `memory/bybit_expanded_derivatives_dataset_builder_r55/r55_1_bybit_expanded_derivatives_feature_dataset.csv`
3. `memory/auto_edge_discovery_engine_r56/r56_1_feature_importance_dataset.csv`
4. `memory/auto_edge_discovery_engine_r56/r56_feature_dataset.csv`

`best_net_r` is rejected as a direction-selection label. Direction-specific long labels are required.

## Search Families

Frozen LONG families:

- `LONG_FUNDING_EXTREME_SHORT`
- `LONG_OVERSOLD_RSI_REVERSAL`
- `LONG_LIQUIDATION_CASCADE_LONG`
- `LONG_BULL_SPIKE_CONFIRMATION`

Thresholds are derived from the train partition only. Holdout is not used for selection.

## Outputs

- `memory/auto_edge_discovery_engine_r56/r57_0_autoedge_long_counter_edge_discovery_report.json`
- `memory/auto_edge_discovery_engine_r56/r57_0_long_candidates_train.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_long_candidates_holdout.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_long_portfolio_overlap_review.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_long_counter_edge_readiness.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_frozen_long_search_space.csv`

## Expected commands

```powershell
python tools/audit_r57_0_autoedge_long_counter_edge_discovery.py
python -m unittest tests.test_autoedge_long_counter_edge_discovery_r57_0
python -u -m data.autoedge_long_counter_edge_discovery_r57_0 --overwrite --progress
python -m unittest discover -s tests
```

## Decision rules

If a train-selected LONG candidate also validates on holdout, the step reports:

`R57_0_LONG_COUNTER_EDGE_DISCOVERY_PASSED_READY_FOR_PORTFOLIO_BLEND_REVIEW_NO_ACTIVATION`

If search completes but no candidate validates:

`R57_0_LONG_COUNTER_EDGE_DISCOVERY_COMPLETED_HELD_NO_VALIDATED_LONG_EDGE_NO_ACTIVATION`

If inputs are missing or unsafe:

`R57_0_LONG_COUNTER_EDGE_DISCOVERY_HELD_INPUT_REPAIR_REQUIRED_NO_ACTIVATION`

## Safety boundaries

The report must keep the following fields false:

- `paper_order_request_created`
- `real_order_request_created`
- `real_order_submitted`
- `live_trading`
- `order_endpoint_used`
- `private_endpoint_used`
- `signed_request_used`
- `api_key_required`
- `runtime_publish_allowed`
- `config_write_allowed`
- `short_edge_runtime_modified`
- `existing_short_edges_modified`
- `risk_percent_increase_applied`
- `capital_runtime_change_allowed`
