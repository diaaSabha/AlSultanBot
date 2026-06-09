# AlSultanBot r56.3 — Economic Logic Filter

Version: `0.45.7.56-r56.3`

Scope: Search-space only. No data read. No Holdout. No OOS. No activation.

## Purpose

r56.3 rejects black-box candidate conditions before any market-data evaluation. It consumes only:

- `memory/auto_edge_discovery_engine_r56/r56_2_candidate_conditions_raw.csv`

It writes:

- `memory/auto_edge_discovery_engine_r56/r56_3_candidate_conditions_filtered.csv`
- `memory/auto_edge_discovery_engine_r56/r56_3_rejected_conditions.csv`
- `memory/auto_edge_discovery_engine_r56/r56_3_economic_logic_filter_report.json`
- `memory/auto_edge_discovery_engine_r56/r56_3_artifact_manifest.json`

## Rejection rules

R1 — Complexity:

- Reject if `feature_count > MAX_CONDITION_FEATURES`.
- Rejection reason: `COMPLEXITY_EXCEEDS_3_FEATURES`.

R2 — Sample floor:

- Deferred to r56.4 because r56.3 is search-space only and must not read data.

R3 — Symbol diversity:

- Deferred to r56.4 because r56.3 is search-space only and must not read data.

R4 — Economic mechanism:

Approved mechanisms only:

- `FUNDING_RATE_REVERSION`
- `LIQUIDATION_CASCADE`
- `CROWDING_REVERSAL`
- `OI_DIVERGENCE`
- `VOLATILITY_REGIME_TRANSITION`
- `BASIS_OR_FLOW_DISLOCATION`

Reject unapproved mechanisms with `UNAPPROVED_MECHANISM:<mechanism>`.

R5 — Direction coherence:

- Verify `direction_allowed=True` from r56.2 output.
- Reject if direction is not `LONG` or `SHORT`.
- Reject if bucket direction was not allowed.

## Acceptance gate

r56.3 passes only when:

- `filtered_condition_count >= 50`
- `economic_filter_applied=True`
- `holdout_used=False`
- `dataset_read=False`
- `r56_3_passed=True`

## Safety boundaries

This module does not read the r55.1 dataset, Train partition, Holdout partition, public network, private endpoints, or order endpoints. It only filters condition definitions created by r56.2.
