# r53.2 — Fixed Signal Candidate Construction / Train Only / No Activation

## Purpose

r53.2 constructs fixed signal candidates from the r53.1 label-first directional sample dataset using **TRAIN rows only**. It is a construction step, not an OOS validation step and not a paper-trading approval.

## Source

Required source directory:

```text
memory/label_first_feature_attribution_r53_1/
```

Required files:

```text
r53_1_label_first_feature_attribution_report.json
r53_1_directional_label_samples.csv
r53_1_feature_attribution.csv
```

## Train Only Rule

r53.2 reads holdout rows only to count and reserve them for r53.3. Candidate construction metrics are calculated from:

```text
split == TRAIN
```

The step explicitly reports:

```text
train_only_candidate_construction_used=True
holdout_metrics_calculated=False
oos_validation_used=False
walk_forward_validation_used=False
parameter_tuning_on_oos=False
```

## Candidate Families

The fixed candidate families are:

1. `ADX_VOLUME_MTF_ALIGNMENT`
2. `TREND_DIRECTION_ADX_VOLUME`
3. `TREND_PULLBACK_RSI_MTF`
4. `RANGE_EXTREME_RSI_LOW_COST`
5. `LOW_COST_ADX_R48_SCORE`
6. `COMPOSITE_INSTITUTIONAL_FILTER`

These are review candidates only. Passing the train-only gate does not prove edge.

## Outputs

```text
memory/fixed_signal_candidate_construction_r53_2/r53_2_fixed_signal_candidate_construction_report.json
memory/fixed_signal_candidate_construction_r53_2/r53_2_fixed_signal_candidates.csv
memory/fixed_signal_candidate_construction_r53_2/r53_2_candidate_rulebook.json
memory/fixed_signal_candidate_construction_r53_2/r53_2_train_condition_seed_review.csv
memory/fixed_signal_candidate_construction_r53_2/r53_2_train_candidate_samples.csv
```

## Next Step

If at least one train-only candidate is eligible for OOS review:

```text
R53_3_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION
```

If no train-only candidate is eligible:

```text
R53_2A_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION
```

## Boundaries

r53.2 does not use network, information bars, price-extension signals, r50/r51 logic, runtime publish, paper start, credentials, private endpoints, signed requests, account endpoints, order endpoints, real orders, or live trading.

HOLDOUT is reserved for r53.3 only.
