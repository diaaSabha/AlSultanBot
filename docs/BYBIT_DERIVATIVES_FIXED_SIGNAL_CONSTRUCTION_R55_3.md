
# AlSultanBot r55.3 — Bybit Derivatives Fixed Signal Construction / Train Only / No Activation

## Purpose

Build fixed signal candidates from the approved r55.2 Bybit derivatives attribution dataset using TRAIN rows only.

This step is candidate construction only. It does not run out-of-sample validation, does not publish runtime parameters, does not start paper trading, and does not create orders.

## Inputs

```text
memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_feature_attribution_report.json
memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv
```

## Outputs

```text
memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_bybit_derivatives_fixed_signal_construction_report.json
memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_bybit_derivatives_fixed_signal_candidates.csv
memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_candidate_rulebook.json
memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_train_bybit_condition_seeds.csv
memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_train_candidate_samples.csv
```

## Candidate gates

```text
min_train_samples = 360
min_train_win_rate = 0.505
min_train_average_net_r > 0
min_train_profit_factor = 1.03
min_symbol_count = 5
max_top_symbol_share = 0.45
```

## Boundaries

```text
holdout_metrics_calculated=False
holdout_used_for_candidate_selection=False
walk_forward_validation_used=False
oos_acceptance_gate_used=False
parameter_tuning_on_oos=False
public_network_requests_executed=False
network_used=False
api_key_required=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
paper_start_allowed=False
real_order_created=False
runtime_parameters_published=False
coin_glass_used=False
information_bars_used=False
price_extension_signal_used=False
r50_r51_signal_used=False
xgb_retrained=False
```

## Next step

If candidates pass TRAIN-only construction:

```text
R55_4_BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION
```

If no candidate is eligible:

```text
R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION
```
