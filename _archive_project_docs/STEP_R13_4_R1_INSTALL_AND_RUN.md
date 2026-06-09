# Step r13.4-r1 — Real Runtime Component Attribution Rerun

Run:

```powershell
python tools\audit_step_r13_4_r1_real_runtime_component_attribution.py
python -m unittest tests.test_real_runtime_component_attribution_rerun -v
python -u -m research.real_runtime_component_attribution_rerun --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
real_runtime_component_attribution_status=REAL_RUNTIME_COMPONENT_ATTRIBUTION_RERUN_COMPLETED
real_runtime_component_attribution_decision=REAL_RUNTIME_COMPONENT_ATTRIBUTION_READY_FOR_CALIBRATION_RERUN
runtime_component_record_count=5000
record_count_matches_expected=True
attribution_record_count=12
component_coverage_pass_count=12
component_variance_present_count=12
compressed_component_count=0
final_score_only_record_count=0
real_runtime_component_attribution_passed=True
next_r13_8_calibration_rerun_required=True
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
