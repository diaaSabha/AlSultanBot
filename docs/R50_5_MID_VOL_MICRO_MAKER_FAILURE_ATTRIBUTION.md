# r50.5 — MID-Vol Micro-Maker Evidence Failure Attribution + Positive Sub-Cell Review

Version: `0.45.7.50-r50.5`

## Purpose

This step consumes r50.4 evidence expansion artifacts and explains why the MID-volatility micro-maker reversion evidence failed to qualify. It does not create a new strategy, does not tune thresholds, does not rerun replay logic, and does not approve paper or runtime.

## Inputs

Default source directory:

```text
memory/information_bar_mid_vol_micro_maker_evidence_r50_4
```

Required files:

```text
r50_4_mid_vol_micro_maker_evidence_report.json
r50_4_evidence_survival_summary.csv
r50_4_pair_evidence_breakdown.csv
r50_4_evidence_replay_trades.csv
r50_4_evidence_alpha_decisions.csv
r50_4_tca_coverage_audit.csv
r50_4_source_status.csv
r50_4_integrity_audit.csv
```

## Outputs

```text
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_mid_vol_micro_maker_failure_attribution_report.json
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_console_failure_attribution_summary.txt
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_root_cause_summary.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_positive_subcell_review.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_pair_failure_attribution.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_gate_pressure_breakdown.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_sample_size_power_review.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_tca_coverage_gap_review.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_trade_distribution_review.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_source_status.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_integrity_audit.csv
memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5/r50_5_feature_contract_audit.csv
```

## Guarantees

- No redesign.
- No new candidate.
- No threshold tuning.
- No grid search.
- No runtime parameter publishing.
- No private endpoints.
- No signed requests.
- No orders.
- No paper start.

## Run

```powershell
python -m unittest tests.test_information_bar_mid_vol_micro_maker_failure_attribution_r50_5
python tools\audit_r50_5_mid_vol_micro_maker_failure_attribution.py
python -u -m data.information_bar_mid_vol_micro_maker_failure_attribution_r50_5 --overwrite-output --progress
```
