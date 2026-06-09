# r55.1 — Bybit Expanded Derivatives Dataset Builder / No Activation

This step joins the approved r53.0 1h label-first feature dataset with the approved r55.0 Bybit public derivatives history.

## Inputs

- `memory/label_first_signal_quality_rebuild_r53_0/r53_0_label_first_feature_dataset.csv`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_open_interest_1h.csv`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_account_ratio_1h.csv`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_funding_rate.csv`

## Added features

- `bybit_oi`
- `bybit_oi_change_pct_1h`
- `bybit_oi_zscore_30`
- `bybit_oi_change_zscore_30`
- `bybit_oi_price_divergence`
- `bybit_long_short_account_ratio`
- `bybit_account_ratio_zscore_30`
- `bybit_crowded_long_flag`
- `bybit_crowded_short_flag`
- `bybit_funding_rate_8h`
- `bybit_funding_zscore_30`

## Run

```powershell
python tools/audit_r55_1_bybit_expanded_derivatives_dataset_builder.py
python -m unittest tests.test_bybit_expanded_derivatives_dataset_builder_r55_1
python -u -m data.bybit_expanded_derivatives_dataset_builder_r55_1 --overwrite-output --progress
```

## Outputs

- `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_dataset_builder_report.json`
- `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`
- `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_derivative_coverage_by_symbol.csv`
- `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_feature_dictionary.json`

## Boundaries

Local file join only. No network, no API key, no private endpoints, no signed requests, no account endpoints, no order endpoints, no candidate selection, no OOS validation, no runtime publish, no paper start, and no live trading.
