# Step r13.8-r2 — Real Runtime Component Calibration Rerun

Run:

```powershell
python tools\audit_step_r13_8_r2_real_runtime_component_calibration.py
python -m unittest tests.test_real_runtime_component_calibration_rerun -v
python -u -m research.real_runtime_component_calibration_rerun --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
real_runtime_component_calibration_status=REAL_RUNTIME_COMPONENT_CALIBRATION_RERUN_COMPLETED
real_runtime_component_calibration_decision=REAL_RUNTIME_COMPONENT_CALIBRATION_READY_FOR_LIFECYCLE_REPLAY_REVIEW
runtime_component_record_count=5000
record_count_matches_expected=True
attribution_component_count=12
selected_calibration_created=True
hard_share_limit_passed=True
variance_passed=True
p90_range_passed=True
max_noisy_component_weight<=0.05
overshoot_prevented=True
real_runtime_component_calibration_passed=True
next_lifecycle_replay_review_required=True
next_lifecycle_replay_rerun_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
