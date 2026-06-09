# r56.6-r1 — Edge Catalog Manager + Economic Mechanism Classification + Monitoring Strictness

This module builds the portfolio catalog from two validated edge sources:

1. Edge #1 from r55.x / r55.6 signal policy:
   `memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6/r55_6_signal_policy.json`
2. Edge #2 from r56.5 AutoEdge validation:
   `memory/auto_edge_discovery_engine_r56/r56_5_validated_edge_catalog.csv`

## Core behavior

- Normalize Edge #1 and Edge #2 into a single portfolio schema.
- Classify Edge #1 as `DOMAIN_HYPOTHESIS` with `STANDARD` monitoring.
- Classify Edge #2 as `AUTOMATED_SEARCH_CONFIRMED` with `STRICT` monitoring.
- Estimate correlation conservatively. If shared signal ledgers are insufficient and both edges are SHORT, use `rho=0.30`.
- Apply Kelly/4 as review-only sizing; no runtime sizing activation.
- Create TTL ledger with different breach thresholds:
  - STANDARD: breach threshold `0.25`
  - STRICT: breach threshold `0.40`
- Write one signal policy per edge.

## Outputs

- `memory/auto_edge_discovery_engine_r56/r56_6_portfolio_manifest.json`
- `memory/auto_edge_discovery_engine_r56/r56_6_edge_catalog.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_edge_correlation_matrix.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_ttl_enrollment_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_edge_signal_policies/edge_policy_*.json`
- `memory/auto_edge_discovery_engine_r56/r56_6_report.json`

## Safety boundaries

No paper start, no real orders, no private endpoints, no signed requests, no live trading, no runtime publish, and no Kelly runtime activation.

## Included test contract update

The package also includes `tests/test_condition_generator_r56_2.py` so the r56.2-r1 test contract matches the deliberate runtime change: r56.2 uses all r56.0 frozen allowed features instead of top-5 eligible features from r56.1. This is test-only compatibility and does not alter r56.2 runtime logic.
