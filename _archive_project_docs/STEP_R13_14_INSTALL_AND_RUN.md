# Step r13.14 — Calibrated Full Lifecycle Rerun

Run:

```powershell
python tools\audit_step_r13_14_calibrated_full_lifecycle_rerun.py
python -m unittest tests.test_calibrated_full_lifecycle_rerun -v
python -u -m research.calibrated_full_lifecycle_rerun --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
calibrated_full_lifecycle_rerun_status=CALIBRATED_FULL_LIFECYCLE_RERUN_COMPLETED
calibrated_full_lifecycle_rerun_decision=CALIBRATED_FULL_LIFECYCLE_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW
full_lifecycle_record_count=5000
record_count_matches_expected=True
calibrated_ready_count=123
calibrated_ready_share_percent=2.46
final_candidate_count=123
calibrated_full_lifecycle_rerun_passed=True
next_candidate_quality_review_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
