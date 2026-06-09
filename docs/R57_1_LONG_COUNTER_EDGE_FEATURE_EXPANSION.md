# r57.1 — LONG Counter-Edge Feature Expansion Research

## Purpose

r57.0-r1 repaired the source bridge and confirmed the short-delta problem, but no LONG counter-edge candidate survived. r57.1 expands the LONG feature set before repeating train-only discovery and holdout validation.

## Feature families

- Bull spike velocity.
- Short squeeze rebound pressure.
- Funding compression reversal.
- Oversold rebound pressure.
- Volatility expansion after oversold/impulse.
- OI + price upside confirmation.
- Multi-symbol upside impulse.
- BTC/ETH lead-lag upside proxy.

All derived features are current/prior-only and are generated without future labels or PnL columns as features.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r57_0_r1_autoedge_long_counter_edge_source_bridge_repair_report.json`
- `memory/auto_edge_discovery_engine_r56/r56_16_24h_paper_lifecycle_observation_review_report.json`
- Default dataset:
  - `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`

## Outputs

- `memory/auto_edge_discovery_engine_r56/r57_1_long_counter_edge_feature_expansion_report.json`
- `memory/auto_edge_discovery_engine_r56/r57_1_source_review.csv`
- `memory/auto_edge_discovery_engine_r56/r57_1_expanded_feature_coverage.csv`
- `memory/auto_edge_discovery_engine_r56/r57_1_expanded_feature_dataset_sample.csv`
- `memory/auto_edge_discovery_engine_r56/r57_1_frozen_expanded_long_search_space.csv`
- `memory/auto_edge_discovery_engine_r56/r57_1_long_feature_expansion_candidates_train.csv`
- `memory/auto_edge_discovery_engine_r56/r57_1_long_feature_expansion_candidates_holdout.csv`
- `memory/auto_edge_discovery_engine_r56/r57_1_long_counter_edge_feature_expansion_readiness.csv`
- `memory/auto_edge_discovery_engine_r56/r57_1_forbidden_feature_audit.csv`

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
- No `best_net_r`, `short_net_r`, PnL, target, label, future, or outcome columns as features.
- Holdout is evaluated only after train candidate selection.

## Decision logic

If a LONG candidate is validated after feature expansion, r57.1 becomes ready for catalog review only, with no activation.

If no LONG candidate is validated, the step is held and the next research direction is data enrichment rather than activation.
