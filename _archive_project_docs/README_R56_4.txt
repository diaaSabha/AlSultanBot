AlSultanBot r56.4 — Train Candidate Builder / Train Partition Only + Candidate Lock / No Holdout

Apply the package by copying its files into the project root.

PowerShell run order:

python tools/audit_r56_4_train_candidate_builder.py
python -m unittest tests.test_train_candidate_builder_r56_4
python -u -m data.train_candidate_builder_r56_4 --overwrite-output --progress
python -m unittest discover -s tests

Expected acceptance:

r56_4_status=TRAIN_CANDIDATE_BUILDER_COMPLETED
source_r56_3_filtered_conditions_loaded=True
filtered_condition_count=126
total_row_count=87723
train_row_count=61406
holdout_row_count_recorded_not_evaluated=26317
holdout_rows_materialized=False
holdout_evaluated=False
holdout_used_for_selection=False
column_alias_map_applied=True
oos_eligible_candidate_count>=1
all_candidates_holdout_seen_at_lock_false=True
all_rule_hashes_sha256=True
r56_4_passed=True
next_step_allowed=r56.5_OOS_WALK_FORWARD_VALIDATOR_NO_ACTIVATION
full suite=OK

Do not approve r56.4 if no candidate passes, if Holdout was evaluated, or if full suite fails.
