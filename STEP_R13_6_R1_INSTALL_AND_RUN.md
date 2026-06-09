# Step r13.6-r1 — Entry Stack Patch Calibration Repair

Run:

```powershell
python tools\audit_step_r13_6_r1_entry_stack_patch_calibration.py
python -m unittest tests.test_entry_stack_patch_calibration_repair_review -v
python -u -m research.entry_stack_patch_calibration_repair_review --overwrite --progress
python -m unittest discover -s tests
```

Expected fields:

```text
entry_stack_patch_calibration_status=ENTRY_STACK_PATCH_CALIBRATION_REPAIR_REVIEW_COMPLETED
entry_stack_patch_calibration_decision=...
component_mapping_record_count=...
mapped_component_count=...
component_count_positive=True
gain_control_grid_created=True
calibration_candidate_count=...
selected_gain_control_calibration_created=True
selected_component_gain=...
selected_repaired_weight=...
selected_original_weight=...
calibrated_score_records_created=True
original_score_std=...
calibrated_score_std=...
std_improvement_ratio=...
original_above_070_share_percent=...
calibrated_above_070_share_percent=...
target_share_passed=...
hard_share_limit_passed=...
engine_patch_calibration_passed=...
runtime_publish_allowed=False
config_write_allowed=False
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[...]
```

Inspect:

```powershell
Import-Csv memory\entry_stack_patch_calibration_repair_review\component_mapping_review.csv | Format-Table -AutoSize
Import-Csv memory\entry_stack_patch_calibration_repair_review\gain_control_calibration_grid.csv | Format-Table -AutoSize
Get-Content memory\entry_stack_patch_calibration_repair_review\selected_gain_control_calibration.json
```

Governance remains locked:

- No Paper Execution
- No PaperBroker activation
- No Orders
- No Market Close
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
- No runtime publish
- No config write
