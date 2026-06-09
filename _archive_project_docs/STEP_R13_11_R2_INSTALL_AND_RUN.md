# Step r13.11-r2 — Entry Engine Runtime Source Patch Validation Rerun

Run:

```powershell
python tools\audit_step_r13_11_r2_runtime_source_patch_validation.py
python -m unittest tests.test_entry_engine_runtime_source_patch_validation_rerun -v
python -u -m research.entry_engine_runtime_source_patch_validation_rerun --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
entry_engine_runtime_source_patch_validation_status=ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_VALIDATION_RERUN_COMPLETED
entry_engine_runtime_source_patch_validation_decision=ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_VALIDATION_READY_FOR_R13_10_RERUN
runtime_source_patch_validation_record_count=5000
real_runtime_component_record_count=5000
final_score_only_record_count=0
component_coverage_pass_count=12
component_variance_present_count>=6
root_files_moved=False
archive_mode=COPY_SAFE_ROOT_PRESERVED
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
