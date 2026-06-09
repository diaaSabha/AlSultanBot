# r56.1 Feature Importance Scanner / Train Partition Only

Version: `0.45.7.56-r56.1-r11`

This step implements the r56.1 feature importance scanner for the AutoEdge Discovery Engine.
It ranks the ten frozen r56.0 features using Train data only.

## Critical r55.1 schema adapter

The actual r55.1 dataset file is:

```text
memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv
```

The actual r55.1 outcome schema does not contain `triple_barrier_label`.
r56.1 derives the logical WIN/LOSS label from `best_net_r`:

```text
best_net_r > 0  => +1 WIN
best_net_r < 0  => -1 LOSS
best_net_r = 0  => 0 neutral, excluded from MI/t-test vectors
```

Column aliases:

```text
bybit_funding_z     -> bybit_funding_zscore_30
bybit_ls_ratio      -> bybit_long_short_account_ratio
oi_price_divergence -> bybit_oi_price_divergence
```

## Computed statistics

For each frozen feature:

- Normalised Mutual Information using five equal-frequency bins.
- Welch t-statistic for continuous features only.
- Cohen's d for continuous features only.
- Categorical/boolean features use NMI-only eligibility.

Eligibility:

```text
continuous:  nmi >= 0.02 and abs(t_stat) >= 2.0
categorical: nmi >= 0.02
```

## Boundaries

- No Holdout feature ranking.
- No OOS validation.
- No condition generation.
- No activation.
- No paper start.
- No real orders.
- No live trading.

## Outputs

```text
memory/auto_edge_discovery_engine_r56/r56_1_feature_importance.csv
memory/auto_edge_discovery_engine_r56/r56_1_report.json
memory/auto_edge_discovery_engine_r56/r56_1_artifact_manifest.json
```


## r56.1-r11 eligibility repair
Continuous features are accepted when absolute Welch t-statistic meets the frozen threshold. NMI remains computed, ranked, and persisted as a diagnostic/secondary statistic. Categorical/boolean features are accepted when NMI or absolute t-statistic meets threshold.


R56.1-r11 directional label repair: feature ranking now derives WIN/LOSS from best_direction_label + long_net_r/short_net_r. best_net_r is diagnostic only and is not used for feature ranking on the real r55.1 schema.
