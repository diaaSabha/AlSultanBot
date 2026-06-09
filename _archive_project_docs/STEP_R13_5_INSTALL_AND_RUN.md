# Step r13.5 — Entry Stack Component Engine Patch Review / Z-Score + Clipping Repair

Run:

```powershell
python tools\audit_step_r13_5_entry_stack_component_engine_patch.py
python -m unittest tests.test_entry_stack_component_engine_patch_review -v
python -u -m research.entry_stack_component_engine_patch_review --overwrite --progress
python -m unittest discover -s tests
```

Expected diagnostic fields:

```text
entry_stack_engine_patch_status=ENTRY_STACK_COMPONENT_ENGINE_PATCH_REVIEW_COMPLETED
entry_stack_engine_patch_decision=...
protected_z_score_formula_created=True
epsilon_protection_created=True
soft_squeeze_formula_created=True
hard_clip_to_soft_squeeze_patch_plan_created=...
epsilon_protection_patch_plan_created=...
hard_clip_finding_count=...
zscore_epsilon_finding_count=...
patch_plan_record_count=...
soft_squeeze_simulation_created=True
soft_squeeze_preserves_tail_detail=True
manual_patch_required=True
review_only_patch_not_applied=True
runtime_publish_allowed=False
config_write_allowed=False
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[...]
```

Then inspect:

```powershell
Get-Content memory\entry_stack_component_engine_patch_review\entry_stack_component_engine_patch_review_report.json
Import-Csv memory\entry_stack_component_engine_patch_review\entry_stack_engine_patch_plan.csv | Format-Table -AutoSize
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
