AlSultanBot r56.1-r7-r1 — Feature Importance Scanner / Train Partition Only Implementation

This package repairs and implements r56.1-r7 only.
It does not start r56.2, read OOS/Holdout, create paper orders, create real orders, or activate trading.

Repairs included:
  - Defines R55_1_REQUIRED_REPORT locally instead of importing a non-exported r56.0 symbol.
  - Excludes neutral label=0 from NMI by mapping it to None.
  - Skips Welch t-test and Cohen's d for categorical/boolean-encoded features.
  - Aligns the audit snippets with the real r56.1-r7 API.

Files:
  research/feature_importance_scanner_r56_1.py
  data/feature_importance_scanner_r56_1.py
  tools/audit_r56_1_feature_importance_scanner.py
  tests/test_feature_importance_scanner_r56_1.py
  docs/FEATURE_IMPORTANCE_SCANNER_R56_1.md

Run from project root:
  python tools/audit_r56_1_feature_importance_scanner.py
  python -m unittest tests.test_feature_importance_scanner_r56_1
  python -u -m data.feature_importance_scanner_r56_1 --overwrite-output --progress
  python -m unittest discover -s tests

Acceptance:
  r56_1_passed=True
  eligible_feature_count >= 3
  holdout_touched=False
  holdout_used_for_feature_ranking=False
  full unittest discover = OK


## r56.1-r7 Source Resolver Repair

This package keeps the r56.0 canonical source contract intact, but resolves older r55.1 local output names actually emitted by the dataset builder:

- canonical report: `r55_1_report.json`
- accepted actual report fallback: `r55_1_bybit_expanded_derivatives_dataset_report.json` or any r55.1 JSON report containing `dataset_contract_passed=True`
- canonical dataset: `r55_1_bybit_expanded_derivatives_feature_dataset.csv (primary actual r55.1 output; old augmented name is fallback only)`
- accepted actual dataset fallback: `r55_1_bybit_expanded_derivatives_feature_dataset.csv` when it contains the full required r56.1 column set

No synthetic data fallback is allowed. If no valid report and dataset are found, r56.1 remains blocked.


r56.1-r7 adds strict source CSV resolver diagnostics and a column-alias normalization layer for real r55.1 headers. It still blocks if required logical columns cannot be resolved and never creates fallback data.


## r56.1-r7 Directional Schema Repair

r55.1 writes `best_direction_label`, `best_net_r`, `bybit_funding_zscore_30`, `bybit_long_short_account_ratio`, and `bybit_oi_price_divergence`. r56.1-r7 normalizes those physical headers into the frozen r56.0 feature names before Train-only ranking. No synthetic rows, no Holdout evaluation, no activation.
