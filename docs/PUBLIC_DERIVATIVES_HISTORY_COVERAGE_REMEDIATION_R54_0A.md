# r54.0A — Public Derivatives History Coverage Remediation / No Activation

This step repairs the r54.0 coverage issue without changing labels, strategy logic, execution logic, sizing, runtime parameters, or activation status.

## Why this step exists

r54.0 confirmed that the full 10,000-hour r53.0 dataset cannot be covered by all public derivatives overlays in one archival pass. Funding can cover a wider range, while open interest, global long/short ratio, and taker long/short ratio behave as recent public futures statistics overlays.

r54.0A therefore creates a derivatives-covered recent-window dataset. The default window is the latest 720 one-hour rows per symbol.

## Public endpoints

- `/fapi/v1/fundingRate`
- `/futures/data/openInterestHist`
- `/futures/data/globalLongShortAccountRatio`
- `/futures/data/takerlongshortRatio`

All endpoints are public and require no API key.

## Remediation behavior

- Uses recent derivatives window mode.
- Does not require full 10,000-hour derivatives coverage.
- Uses chunked time-window pagination for derivatives endpoints.
- Preserves r53.0 triple-barrier labels.
- Does not select strategy candidates.
- Does not perform OOS validation.
- Does not start paper trading or create orders.

## Outputs

- `memory/public_derivatives_history_coverage_remediation_r54_0a/r54_0a_public_derivatives_history_coverage_remediation_report.json`
- `memory/public_derivatives_history_coverage_remediation_r54_0a/r54_0a_derivatives_recent_window_feature_dataset.csv`
- `memory/public_derivatives_history_coverage_remediation_r54_0a/r54_0a_derivative_fetch_manifest.csv`
- `memory/public_derivatives_history_coverage_remediation_r54_0a/r54_0a_derivative_coverage_by_symbol.csv`
- `memory/public_derivatives_history_coverage_remediation_r54_0a/r54_0a_feature_dictionary.json`

## Passing meaning

A passing r54.0A only means the recent derivatives-covered dataset is ready for r54.1 feature attribution. It is not edge approval, not paper-start approval, and not runtime approval.
