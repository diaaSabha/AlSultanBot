# r56.5 — OOS Walk-Forward Validator

**Version:** `0.45.7.56-r56.5`  
**Mode:** Holdout first-and-only read / no tuning / no activation

## Purpose

This module validates the SHA-256 locked candidates produced by r56.4 on the Holdout partition only. It is the first module in r56 that is allowed to materialize Holdout rows. All locked candidates are evaluated on all six expanding OOS windows in a single run.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r56_4_oos_eligible_candidates.csv`
- Fallback: `memory/auto_edge_discovery_engine_r56/r56_4_locked_candidates/*.json`
- r55.1 dataset:
  `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`

## Dataset schema alignment

r56.5 preserves the r56.1-r10 / r56.4 schema decisions:

```text
LABEL_COL = best_net_r
NET_R_COL = best_net_r
SYMBOL_COL = symbol
TIMESTAMP_COL = open_time_ms
```

Column aliases:

```text
bybit_funding_z     -> bybit_funding_zscore_30
bybit_ls_ratio      -> bybit_long_short_account_ratio
oi_price_divergence -> bybit_oi_price_divergence
```

## OOS windows

The last 30% chronological Holdout partition is split into six expanding windows:

```text
W01 = first 1/6 of Holdout
W02 = first 2/6 of Holdout
W03 = first 3/6 of Holdout
W04 = first 4/6 of Holdout
W05 = first 5/6 of Holdout
W06 = full Holdout
```

## Rule hash verification

Before OOS evaluation, each candidate rule hash is recomputed from:

```text
features_used
bucket_ids
direction
mechanism_hint
```

Any mismatch blocks the candidate with:

```text
RULE_HASH_TAMPERED_CANDIDATE_INVALID
```

## OOS gates

A candidate passes r56.5 only if the full Holdout window and window stability satisfy:

```text
oos_sample_count >= 100
oos_win_rate > 0.50
oos_avg_net_r > 0.0
oos_profit_factor > 1.00
oos_windows_passed >= 3 of 6
```

Each window is evaluated using the same condition/bucket matching logic as r56.4, without parameter changes.

## Confidence interval

For every candidate, r56.5 computes 95% confidence interval on OOS win rate:

```text
CI = WR ± 1.96 * sqrt(WR * (1 - WR) / n)
```

## Outputs

```text
memory/auto_edge_discovery_engine_r56/r56_5_validated_edge_catalog.csv
memory/auto_edge_discovery_engine_r56/r56_5_rejected_oos_candidates.csv
memory/auto_edge_discovery_engine_r56/r56_5_oos_candidate_evaluations.csv
memory/auto_edge_discovery_engine_r56/r56_5_oos_window_results.csv
memory/auto_edge_discovery_engine_r56/r56_5_edge_signal_policies/signal_policy_{candidate_id}.json
memory/auto_edge_discovery_engine_r56/r56_5_oos_walk_forward_validator_report.json
memory/auto_edge_discovery_engine_r56/r56_5_artifact_manifest.json
```

## Safety boundaries

```text
parameter_tuning_on_oos=False
thresholds_modified_after_oos=False
holdout_used_for_selection=False
paper_start_allowed=False
live_trading=False
real_order_request_created=False
network_used=False
```

## Acceptance gate

```text
validated_edge_count >= 1
all validated edges have oos_passed=True
all validated edges have intact rule_hash
parameter_tuning_on_oos=False
holdout_used_for_selection=False
```
