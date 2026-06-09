# r54.2 — Public Derivatives Fixed Signal Construction / Train Only / No Activation

This step constructs fixed signal candidates from the r54.1 public derivatives directional sample file.

## Scope

- Reads r54.1 outputs only.
- Uses `split == TRAIN` rows only for condition seed discovery and candidate metrics.
- Ignores HOLDOUT metrics completely; HOLDOUT is reserved for r54.3.
- Uses public derivatives features from the r54.0A recent window dataset.
- Does not call the network.
- Does not start paper trading, publish runtime parameters, create paper orders, or create real orders.
- Does not use information bars or the r50/r51 price-extension signal path.

## Outputs

`memory/public_derivatives_fixed_signal_construction_r54_2/`:

- `r54_2_public_derivatives_fixed_signal_construction_report.json`
- `r54_2_public_derivatives_fixed_signal_candidates.csv`
- `r54_2_candidate_rulebook.json`
- `r54_2_train_derivative_condition_seeds.csv`
- `r54_2_train_candidate_samples.csv`

## Candidate gate

A candidate is only eligible for r54.3 OOS review if it passes all TRAIN-only checks:

- minimum train samples
- minimum train win rate
- positive train average net R
- minimum train profit factor
- minimum symbol diversity
- maximum top-symbol concentration

Eligibility does not approve paper trading. It only allows r54.3 OOS validation.
