# Step r13.6 — Entry Stack Engine Patch Application Review

Run:

```powershell
python tools\audit_step_r13_6_entry_stack_engine_patch_application.py
python -m unittest tests.test_entry_stack_engine_patch_application_review -v
python -u -m research.entry_stack_engine_patch_application_review --overwrite --progress
python -m unittest discover -s tests
```

Expected fields:

```text
entry_stack_patch_application_status=ENTRY_STACK_ENGINE_PATCH_APPLICATION_REVIEW_COMPLETED
entry_stack_patch_application_decision=...
protected_z_score_formula_applied_review_only=True
epsilon_protection_applied_review_only=True
soft_squeeze_applied_review_only=True
component_patch_applied_review_only=True
repaired_score_records_created=True
distribution_comparison_created=True
regime_threshold_preview_created=True
original_score_std=...
repaired_score_std=...
std_improvement_ratio=...
original_p90_score=...
repaired_p90_score=...
original_above_070_share_percent=...
repaired_above_070_share_percent=...
target_share_passed=...
variance_passed=...
tail_reach_passed=...
engine_patch_application_passed=...
review_only_patch_not_runtime=True
runtime_publish_allowed=False
config_write_allowed=False
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[...]
```

Inspect outputs:

```powershell
Import-Csv memory\entry_stack_engine_patch_application_review\entry_stack_distribution_comparison.csv | Format-Table -AutoSize
Import-Csv memory\entry_stack_engine_patch_application_review\regime_adaptive_threshold_preview.csv | Format-Table -AutoSize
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
