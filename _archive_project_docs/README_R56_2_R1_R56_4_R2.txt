AlSultanBot r56.2-r1 + r56.4-r2 Focused Repair

Scope: two changes only.

1) r56.2-r1 Condition Generator
- Does NOT use r56.1 eligible=True as the feature filter.
- Uses every frozen r56.0 allowed feature via allowed_feature_names(), with frozen fallbacks.
- Keeps no-data-read / no-Holdout boundaries.
- Report markers:
  feature_selection_mode=ALL_R56_0_FROZEN_ALLOWED_FEATURES
  uses_r56_1_eligible_filter=False

2) r56.4-r2 Train Candidate Builder
- Uses explicit r55.1 directional labels for win/loss:
  LONG  -> long_label
  SHORT -> short_label
- Uses directional net_r only for economics:
  LONG  -> long_net_r
  SHORT -> short_net_r
- best_net_r remains diagnostic only and is not used for gates.
- Report markers:
  label_source=long_label_OR_short_label_BY_CONDITION_DIRECTION
  net_r_source=long_net_r_OR_short_net_r_BY_CONDITION_DIRECTION
  directional_label_columns_applied=True
  best_net_r_used_for_train_metrics=False

Recommended run order after applying patch:

python tools/audit_r56_2_condition_generator.py
python -m unittest tests.test_condition_generator_r56_2
python -u -m data.condition_generator_r56_2 --overwrite-output --progress

python tools/audit_r56_3_economic_logic_filter.py
python -m unittest tests.test_economic_logic_filter_r56_3
python -u -m data.economic_logic_filter_r56_3 --overwrite-output --progress

python tools/audit_r56_4_train_candidate_builder.py
python -m unittest tests.test_train_candidate_builder_r56_4
python -u -m data.train_candidate_builder_r56_4 --overwrite-output --progress

python tools/audit_r56_5_oos_edge_validator.py
python -m unittest tests.test_oos_edge_validator_r56_5
python -u -m data.oos_edge_validator_r56_5 --overwrite-output --progress

python -m unittest discover -s tests
