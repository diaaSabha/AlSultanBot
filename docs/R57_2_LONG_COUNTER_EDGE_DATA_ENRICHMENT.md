# r57.2 — LONG Counter-Edge Data Enrichment Research

## Purpose

r57.1-r1 repaired feature-expansion stability and expanded the LONG search space, but no LONG counter-edge candidate was selected or validated. r57.2 enriches the local dataset with additional current/prior-only LONG shock proxies before repeating train-only selection and holdout validation.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r57_1_long_counter_edge_feature_expansion_report.json`
- Default local dataset:
  - `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`

## Enriched LONG feature families

- Funding negative pressure.
- Funding compression/reversal.
- Open-interest upside impulse.
- Open-interest acceleration upside.
- Bull spike velocity.
- Short squeeze proxy.
- Market-wide upside breadth.
- BTC/ETH lead-lag upside proxy.
- Oversold rebound pressure.
- Volatility expansion upside.
- Liquidation reversal proxy.
- Cross-symbol upside shock.
- Rebound after local loss.
- Funding/OI bullish divergence.
- Volume-confirmed rebound.
- Multi-signal LONG pressure.

All enriched features are current/prior-only and do not use future labels, PnL, `best_net_r`, `short_net_r`, or any target/outcome columns as features.

## Outputs

- `memory/auto_edge_discovery_engine_r56/r57_2_long_counter_edge_data_enrichment_report.json`
- `memory/auto_edge_discovery_engine_r56/r57_2_source_review.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_enriched_feature_coverage.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_enriched_feature_dataset_sample.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_frozen_enriched_long_search_space.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_long_enriched_candidates_train.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_long_enriched_candidates_holdout.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_long_counter_edge_data_enrichment_readiness.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_forbidden_feature_audit.csv`

## Boundaries

- No API keys.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order requests.
- No real orders.
- No live trading.
- No runtime activation.
- No modification to existing SHORT edges.
- Holdout is touched only after train candidate selection.

## Decision logic

If a LONG candidate validates on holdout after data enrichment, r57.2 becomes ready for catalog review only.

If no LONG candidate validates, r57.2 remains held and the next correct research path is alternative data or rule-family redesign, not activation.
