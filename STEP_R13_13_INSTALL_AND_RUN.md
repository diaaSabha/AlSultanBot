# Step r13.13 — Calibrated Lifecycle Replay Review

Run:

```powershell
python tools\audit_step_r13_13_calibrated_lifecycle_replay.py
python -m unittest tests.test_calibrated_lifecycle_replay_review -v
python -u -m research.calibrated_lifecycle_replay_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
calibrated_lifecycle_replay_status=CALIBRATED_LIFECYCLE_REPLAY_REVIEW_COMPLETED
calibrated_lifecycle_replay_decision=CALIBRATED_LIFECYCLE_REPLAY_REVIEW_READY_FOR_NEXT_REVIEW
lifecycle_record_count=5000
record_count_matches_expected=True
threshold_pass_count>0
calibrated_ready_count>0
calibrated_ready_share_percent between 1 and 8
ready_share_improvement_percent>=1
final_score_only_record_count=0
ready_share_target_passed=True
ready_share_hard_limit_passed=True
post_threshold_gate_retention_passed=True
calibrated_lifecycle_replay_passed=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
