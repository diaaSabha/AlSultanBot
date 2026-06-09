# r57.0-r1 — LONG Counter-Edge Source Bridge + Search Gate Repair

## Purpose

This step repairs r57.0's source bridge so it reads r56.16 recursively and correctly detects:

- `r56_16_passed=true`
- `short_delta_exposure_detected=true`
- `long_counter_edge_required=true`
- `max_drawdown_r`

It then reruns LONG-only counter-edge discovery using `long_net_r` as the label and a frozen train-only search space.

## Boundaries

- No API keys.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order requests.
- No real orders.
- No live trading.
- No runtime activation.
- No modification to the existing SHORT edges.
- No `best_net_r` or `short_net_r` as features.
- Holdout is used only after train candidate selection.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r56_16_24h_paper_lifecycle_observation_review_report.json`
- By default:
  - `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`

## Outputs

- `memory/auto_edge_discovery_engine_r56/r57_0_r1_autoedge_long_counter_edge_source_bridge_repair_report.json`
- `memory/auto_edge_discovery_engine_r56/r57_0_r1_source_bridge_audit.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_r1_frozen_long_search_space.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_r1_long_candidates_train.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_r1_long_candidates_holdout.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_r1_long_counter_edge_readiness.csv`
- `memory/auto_edge_discovery_engine_r56/r57_0_r1_feature_coverage.csv`

## Decision logic

If the source bridge is repaired and the search gate is clean, but no LONG candidate survives holdout, the step is completed but held with no activation.

If a LONG candidate survives holdout, the next step is catalog review only, still with no activation.
