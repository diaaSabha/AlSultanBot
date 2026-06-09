# r54.3 — Public Derivatives Walk-Forward OOS Validation / No Activation

Validates r54.2 fixed public-derivatives candidates on the reserved HOLDOUT split only.

## Guarantees

- Candidate rules are loaded from r54.2.
- Candidate rules are not changed in r54.3.
- HOLDOUT is used only for validation, not for selection or tuning.
- No public network calls.
- No paper trading, real orders, runtime publish, sizing changes, or live trading.
- No information bars, no price-extension signal, no r50/r51 logic.

## Outputs

- `r54_3_public_derivatives_walk_forward_oos_validation_report.json`
- `r54_3_oos_candidate_metrics.csv`
- `r54_3_oos_window_metrics.csv`
- `r54_3_oos_candidate_samples.csv`
- `r54_3_validation_manifest.json`

## Next step

If at least one candidate passes the OOS gates, the next step is `R54_4_PUBLIC_DERIVATIVES_ACCEPTANCE_GATE_REVIEW_NO_ACTIVATION`.
If all candidates fail OOS, the next step is `R54_2A_PUBLIC_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION`.
