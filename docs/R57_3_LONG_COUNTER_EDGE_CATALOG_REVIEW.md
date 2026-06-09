# r57.3 — LONG Counter-Edge Catalog Review

## Purpose

Review r57.2 validated LONG counter-edge candidates and select one catalog candidate for a later replay-only hedge test against the current SHORT-only portfolio exposure.

## Scope

- Candidate Selection
- Mechanism Validation
- Portfolio Hedge Fit Review
- Source r57.2 Artifact Review
- Safety Boundary Review

## Inputs

- `memory/auto_edge_discovery_engine_r56/r57_2_long_counter_edge_data_enrichment_report.json`
- `memory/auto_edge_discovery_engine_r56/r57_2_long_enriched_candidates_train.csv`
- `memory/auto_edge_discovery_engine_r56/r57_2_long_enriched_candidates_holdout.csv`

## Outputs

- `r57_3_long_counter_edge_catalog_review_report.json`
- `r57_3_long_counter_edge_catalog.csv`
- `r57_3_selected_long_counter_edge.csv`
- `r57_3_mechanism_validation.csv`
- `r57_3_portfolio_hedge_fit_review.csv`
- `r57_3_source_review.csv`
- `r57_3_safety_review.csv`

## Boundaries

This step does not create orders, does not use private endpoints, does not use signed requests, does not start a runtime, does not activate live trading, and does not modify existing SHORT edges. The next step, if passed, is replay-only portfolio hedge validation.
