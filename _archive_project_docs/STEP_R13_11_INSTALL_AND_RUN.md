# Step r13.11 — Entry Engine Runtime Source Patch

Run:

```powershell
python tools\audit_step_r13_11_entry_engine_runtime_source_patch.py
python -m unittest tests.test_entry_engine_runtime_source_patch -v
python -u -m research.entry_engine_runtime_source_patch --overwrite --progress
python -m unittest discover -s tests
```

Expected fields:

```text
entry_engine_runtime_source_patch_status=ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_COMPLETED
entry_engine_runtime_source_patch_decision=ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_READY_FOR_RUNTIME_COMPONENT_REVIEW_RERUN
runtime_source_patched_records_created=True
runtime_source_patched_record_count=5000
real_runtime_component_record_count=5000
final_score_only_record_count=0
component_coverage_pass_count=12
component_variance_present_count>=6
root_runbook_archive_move_count=...
root_cleanup_touched_runtime_files=False
runtime_publish_allowed=False
config_write_allowed=False
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[]
```

Optional: disable root organization if you want to test first:

```powershell
python -u -m research.entry_engine_runtime_source_patch --overwrite --progress --no-organize-root-files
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
