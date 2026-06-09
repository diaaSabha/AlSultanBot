# r57.4 — LONG/SHORT Portfolio Hedge Replay

Version: `0.45.7.57-r57.4`

## Purpose

Replay the selected r57.3 LONG counter-edge against the existing r56.15-r3 SHORT paper observation ledger and measure:

- drawdown reduction
- net R preservation
- selected LONG hedge fit
- safety boundary cleanliness

This is a diagnostic replay only. It does not activate a runtime and does not create orders.

## Inputs

Expected under `memory/auto_edge_discovery_engine_r56`:

- `r57_3_long_counter_edge_catalog_review_report.json`
- `r57_3_selected_long_counter_edge.csv`
- `r57_2_long_enriched_candidates_holdout.csv`
- `r57_2_long_enriched_candidates_train.csv` optional fallback
- `r56_16_24h_paper_lifecycle_observation_review_report.json`
- `r56_15_r3_closed_observations.csv`

## Outputs

- `r57_4_long_short_portfolio_hedge_replay_report.json`
- `r57_4_portfolio_replay_timeline.csv`
- `r57_4_hedge_replay_summary.csv`
- `r57_4_drawdown_comparison.csv`
- `r57_4_selected_long_edge_review.csv`
- `r57_4_safety_review.csv`

## Boundaries

- No orders
- No live trading
- No private endpoints
- No signed requests
- No API key
- No network
- No runtime activation
- No parameter tuning during replay

## Decision

A pass means the selected LONG counter-edge is ready for the next paper/shadow portfolio observation review. It is not a real trading approval.
