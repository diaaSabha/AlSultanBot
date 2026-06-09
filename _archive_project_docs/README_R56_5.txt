AlSultanBot r56.5 — OOS Walk-Forward Validator / Holdout First-and-Only Read / No Tuning / No Activation

Apply package at project root, then run:

python tools/audit_r56_5_oos_edge_validator.py
python -m unittest tests.test_oos_edge_validator_r56_5
python -u -m data.oos_edge_validator_r56_5 --overwrite-output --progress
python -m unittest discover -s tests

Expected pass fields:

r56_5_status=OOS_WALK_FORWARD_VALIDATOR_COMPLETED
r56_5_decision=OOS_WALK_FORWARD_VALIDATOR_READY_FOR_R56_6_EDGE_CATALOG_MANAGER_NO_ACTIVATION
source_r56_4_locked_candidates_loaded=True
locked_candidate_count=34
holdout_first_and_only_read=True
oos_window_count=6
validated_edge_count>=1
rule_hash_tampered_count=0
all_parameter_tuning_on_oos_false=True
all_holdout_used_for_selection_false=True
r56_5_passed=True
next_step_allowed=r56.6_EDGE_CATALOG_MANAGER_NO_ACTIVATION

If validated_edge_count=0, do not tune thresholds after seeing Holdout. The Holdout result is final for this run.
