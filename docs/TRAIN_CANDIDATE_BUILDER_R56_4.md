# r56.4 — Train Candidate Builder / Train Partition Only + Candidate Lock / No Holdout

Version: `0.45.7.56-r56.4`

## Purpose

Evaluate every r56.3 filtered condition on the Train partition only, compute train metrics, apply the six Train gates, and lock every passing candidate with a SHA-256 rule hash before any OOS/Holdout access.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r56_3_candidate_conditions_filtered.csv`
- `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`

## r55.1 schema fixes carried from r56.1-r10

```python
LABEL_COL = "best_net_r"
NET_R_COL = "best_net_r"
SYMBOL_COL = "symbol"
TIMESTAMP_COL = "open_time_ms"
COLUMN_ALIAS_MAP = {
    "bybit_funding_z": "bybit_funding_zscore_30",
    "bybit_ls_ratio": "bybit_long_short_account_ratio",
    "oi_price_divergence": "bybit_oi_price_divergence",
}
```

`best_net_r > 0` is parsed as WIN, `best_net_r < 0` as LOSS, and `best_net_r == 0` as neutral.

## Train-only split

The module counts the full CSV to record the Holdout count, then materializes only the first 70% chronological Train rows. Holdout rows are not materialized, evaluated, or used for selection.

## Bucket matching

Condition features use logical names from r56.2/r56.3. Bucket matching resolves each logical feature through `COLUMN_ALIAS_MAP` before reading a dataset column.

## Metrics

For each condition:

- `sample_count`
- `win_rate`
- `avg_net_r`
- `profit_factor`
- `symbol_count`
- `top_symbol_share`

## Train gates

- `win_rate > 0.50`
- `avg_net_r > 0.0`
- `profit_factor >= 1.05`
- `sample_count >= 500`
- `symbol_count >= 4`
- `top_symbol_share <= 0.35`

## Outputs

- `r56_4_oos_eligible_candidates.csv`
- `r56_4_train_candidate_evaluations.csv`
- `r56_4_rejected_train_candidates.csv`
- `r56_4_locked_candidates/*.json`
- `r56_4_train_candidate_builder_report.json`
- `r56_4_artifact_manifest.json`

## Safety boundaries

No Holdout evaluation, no OOS, no tuning, no activation, no paper start, no live trading, no orders, no network.

## r56.4-r2 Focused Repair

This revision uses explicit directional labels for win/loss and directional net_r for economics:

- LONG condition: `label = long_label`, `net_r = long_net_r`
- SHORT condition: `label = short_label`, `net_r = short_net_r`
- `best_net_r` is diagnostic only.

This prevents the best-direction baseline from inflating win-rate gates.
