# r54.0 — Public Derivatives Feature Expansion / No Activation

This step extends the r53.0 1h label-first dataset with public Binance USD-M derivatives context. It does not select a strategy, calculate OOS approval, publish runtime parameters, start paper trading, or create orders.

## Inputs

- `memory/label_first_signal_quality_rebuild_r53_0/r53_0_label_first_signal_quality_rebuild_report.json`
- `memory/label_first_signal_quality_rebuild_r53_0/r53_0_label_first_feature_dataset.csv`

## Public endpoints

- `/fapi/v1/fundingRate`
- `/futures/data/openInterestHist`
- `/futures/data/globalLongShortAccountRatio`
- `/futures/data/takerlongshortRatio`

All endpoints are public and require no API key.

## Added features

- `funding_rate_8h`, `funding_zscore_30`, `funding_extreme_flag`
- `oi_usd`, `oi_change_pct_1h`, `oi_zscore_30`, `oi_price_divergence`
- `ls_ratio`, `ls_crowded_long`, `ls_crowded_short`
- `taker_buy_ratio`, `aggressive_buy_flag`, `aggressive_sell_flag`

## Outputs

- `memory/public_derivatives_feature_expansion_r54_0/r54_0_public_derivatives_feature_expansion_report.json`
- `memory/public_derivatives_feature_expansion_r54_0/r54_0_derivatives_augmented_feature_dataset.csv`
- `memory/public_derivatives_feature_expansion_r54_0/r54_0_derivative_fetch_manifest.csv`
- `memory/public_derivatives_feature_expansion_r54_0/r54_0_derivative_coverage_by_symbol.csv`
- `memory/public_derivatives_feature_expansion_r54_0/r54_0_feature_dictionary.json`

## Acceptance meaning

A passing r54.0 only means the augmented dataset is ready for r54.1 feature attribution. It is not edge approval and not paper-start approval.
