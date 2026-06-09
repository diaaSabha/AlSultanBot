
# r55.2 — Bybit Derivatives Feature Attribution / No Activation

This step reads the approved r55.1 Bybit-expanded 1h label-first dataset and performs attribution only.

## Inputs

- `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_dataset_builder_report.json`
- `memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv`

## Outputs

- `memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_feature_attribution_report.json`
- `memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv`
- `memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivative_feature_attribution.csv`
- `memory/bybit_derivatives_feature_attribution_r55_2/r55_2_top_bybit_derivative_conditions.csv`
- `memory/bybit_derivatives_feature_attribution_r55_2/r55_2_attribution_dictionary.json`

## Analyzed feature families

- Bybit funding rate and funding z-score buckets
- Bybit open-interest level, change, z-score, and price-divergence states
- Bybit long/short account ratio states
- Derivative crowding / contrarian setups
- Interactions between derivatives, direction, regime, ADX, RSI, cost, and 4h alignment

## Run

```powershell
python tools/audit_r55_2_bybit_derivatives_feature_attribution.py
python -m unittest tests.test_bybit_derivatives_feature_attribution_r55_2
python -u -m data.bybit_derivatives_feature_attribution_r55_2 --overwrite-output --progress
```

## Boundaries

This is attribution only. It performs no network requests, requires no API key, does not use CoinGlass, does not construct candidates, does not tune parameters, does not run OOS acceptance, does not publish runtime parameters, does not start paper trading, and does not create orders.
