# AlSultanBot r55.7A-r1 — r55.4 Rare Edge Historical Observation Backfill Replay / No Real Orders

## Purpose

r55.7 live-only observation can take too long because r55.4 is intentionally rare. r55.7A-r1 replays the exact same approved r55.4 signal over the existing 720-day Bybit derivatives directional dataset and writes a separate historical backfill ledger.

## Important separation

- r55.7A-r1 is historical replay evidence.
- r55.7 remains the live public observation runner.
- r55.7A-r1 does not replace live observation.
- r55.7A-r1 does not modify the live ledger.

## Inputs

```text
memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv
memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_candidate_rulebook.json
memory/bybit_derivatives_walk_forward_oos_validation_r55_4/r55_4_bybit_derivatives_walk_forward_oos_validation_report.json
memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6/r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json
```

## Outputs

```text
memory/bybit_derivatives_historical_observation_backfill_replay_r55_7a/r55_7a_bybit_derivatives_historical_observation_backfill_replay_report.json
memory/bybit_derivatives_historical_observation_backfill_replay_r55_7a/r55_7a_historical_observation_backfill_ledger.csv
memory/bybit_derivatives_historical_observation_backfill_replay_r55_7a/r55_7a_historical_observation_window_metrics.csv
memory/bybit_derivatives_historical_observation_backfill_replay_r55_7a/r55_7a_backfill_manifest.json
```

## Boundaries

No network, no API key, no private endpoints, no signed requests, no account/order endpoints, no paper broker endpoint, no paper/real orders, no live trading, no runtime publish.


## r55.7A-r1 hotfix

Adds a resolver for r55.3 candidate_id vs rulebook candidate_name mismatch. It can resolve the approved r55.4 signal from the candidate CSV/rulebook without changing the frozen signal rule.
