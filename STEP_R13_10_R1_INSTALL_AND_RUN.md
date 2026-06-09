# Step r13.10-r1 — Runtime Component Telemetry Review Rerun on Patched Source

Run:

```powershell
python tools\audit_step_r13_10_r1_runtime_component_telemetry_rerun.py
python -m unittest tests.test_runtime_component_telemetry_review_rerun_on_patched_source -v
python -u -m research.runtime_component_telemetry_review_rerun_on_patched_source --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
runtime_component_telemetry_rerun_status=RUNTIME_COMPONENT_TELEMETRY_REVIEW_RERUN_COMPLETED
runtime_component_telemetry_rerun_decision=RUNTIME_COMPONENT_TELEMETRY_REVIEW_READY_FOR_ATTRIBUTION_RERUN
runtime_component_review_record_count=5000
record_count_matches_expected=True
real_runtime_component_record_count=5000
final_score_only_record_count=0
component_coverage_pass_count=12
component_variance_present_count>=6
gate_fail_count=0
next_r13_4_attribution_rerun_required=True
next_r13_8_calibration_rerun_required=True
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
