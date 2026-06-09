# Step r13.7 — Entry Stack Component Telemetry Expansion

Run:

```powershell
python tools\audit_step_r13_7_entry_stack_component_telemetry.py
python -m unittest tests.test_entry_stack_component_telemetry_expansion_review -v
python -u -m research.entry_stack_component_telemetry_expansion_review --overwrite --progress
python -m unittest discover -s tests
```

Expected fields:

```text
component_telemetry_status=ENTRY_STACK_COMPONENT_TELEMETRY_EXPANSION_REVIEW_COMPLETED
component_telemetry_decision=ENTRY_STACK_COMPONENT_TELEMETRY_READY_FOR_COMPONENT_ATTRIBUTION_RERUN
expanded_telemetry_records_created=True
expanded_telemetry_record_count=5000
created_component_count>=8
healthy_component_count>=4
minimum_component_coverage_percent>=95
telemetry_readiness_passed=True
real_component_columns_injected_review_only=True
final_score_only_dependency_removed_for_review=True
next_component_attribution_rerun_required=True
next_patch_calibration_rerun_required=True
runtime_publish_allowed=False
config_write_allowed=False
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[]
```

Inspect outputs:

```powershell
Import-Csv memory\entry_stack_component_telemetry_expansion_review\expanded_component_distribution_stats.csv | Format-Table -AutoSize
Import-Csv memory\entry_stack_component_telemetry_expansion_review\component_telemetry_readiness_checks.csv | Format-Table -AutoSize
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
