# r54.1 — Public Derivatives Feature Attribution / Recent Window / No Activation

Purpose: diagnose whether public Binance derivatives features from r54.0A separate winning directional labels from losing labels.

Inputs:

- `memory/public_derivatives_history_coverage_remediation_r54_0a/r54_0a_public_derivatives_history_coverage_remediation_report.json`
- `memory/public_derivatives_history_coverage_remediation_r54_0a/r54_0a_derivatives_recent_window_feature_dataset.csv`

Outputs:

- `memory/public_derivatives_feature_attribution_r54_1/r54_1_public_derivatives_feature_attribution_report.json`
- `memory/public_derivatives_feature_attribution_r54_1/r54_1_derivatives_directional_samples.csv`
- `memory/public_derivatives_feature_attribution_r54_1/r54_1_derivative_feature_attribution.csv`
- `memory/public_derivatives_feature_attribution_r54_1/r54_1_top_derivative_conditions.csv`
- `memory/public_derivatives_feature_attribution_r54_1/r54_1_attribution_dictionary.json`

Rules:

- Recent-window attribution only.
- No public network calls.
- No signal candidate selection.
- No OOS acceptance.
- No paper trading or real trading.
- No runtime parameter publishing.

Next step if the contract passes:

`R54_2_PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION`
