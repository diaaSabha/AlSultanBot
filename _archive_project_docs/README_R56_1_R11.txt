AlSultanBot r56.1-r11 — Feature Importance Scanner / Directional Net-R Label Repair

Apply from project root:
  C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Files included:
  research/feature_importance_scanner_r56_1.py
  data/feature_importance_scanner_r56_1.py
  tools/audit_r56_1_feature_importance_scanner.py
  tests/test_feature_importance_scanner_r56_1.py
  docs/FEATURE_IMPORTANCE_SCANNER_R56_1.md

Run order:
  python tools/audit_r56_1_feature_importance_scanner.py
  python -m unittest tests.test_feature_importance_scanner_r56_1
  python -u -m data.feature_importance_scanner_r56_1 --overwrite-output --progress
  python -m unittest discover -s tests

Expected runtime output:
  total_row_count=87723
  train_row_count=61406
  holdout_row_count_recorded_not_evaluated=26317
  holdout_touched=False
  ranked_feature_count=10
  eligible_feature_count>=3
  r56_1_passed=True
  next_step_allowed=r56.2_CONDITION_GENERATOR_NO_ACTIVATION

Core fix:
  r55.1 actual label is derived from best_net_r, not best_direction_label.
  best_net_r > 0 = WIN, best_net_r < 0 = LOSS.

No activation, no paper start, no real orders, no live trading.


R56.1-r11 directional label repair: feature ranking now derives WIN/LOSS from best_direction_label + long_net_r/short_net_r. best_net_r is diagnostic only and is not used for feature ranking on the real r55.1 schema.
