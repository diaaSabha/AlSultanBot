AlSultanBot r57.1 — LONG Counter-Edge Feature Expansion Research
Version: 0.45.7.57-r57.1

Install from project root after extracting/copying files over the project.

Run:
  python tools/audit_r57_1_long_counter_edge_feature_expansion.py
  python -m unittest tests.test_autoedge_long_counter_edge_feature_expansion_r57_1
  python -u -m data.autoedge_long_counter_edge_feature_expansion_r57_1 --overwrite --progress
  python -m unittest discover -s tests

Safety:
  No API keys, no private endpoints, no signed requests, no orders, no live trading, no runtime activation.

Important fields:
  source_ready_for_feature_expansion=
  expanded_feature_count=
  usable_expanded_feature_count=
  selected_train_candidate_count=
  holdout_validated_candidate_count=
  long_counter_edge_candidate_found=
  feature_expansion_completed=
  forbidden_search_space_count=
  r57_1_decision=
  r57_1_passed=
  blocker_summary=
