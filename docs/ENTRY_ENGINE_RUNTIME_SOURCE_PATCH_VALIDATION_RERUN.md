# Step r13.11-r2 — Entry Engine Runtime Source Patch Validation Rerun

## Purpose

This step validates the r13.11 runtime component patch using a copy-safe archive mode.

It does not move root files. It only copies root runbooks to `docs/project_runbooks_archive` while preserving root compatibility files required by older static audits.

## Outputs

- `runtime_source_patch_validation_records.csv`
- `runtime_source_patch_component_validation.csv`
- `copy_safe_root_archive_manifest.csv`
- `entry_engine_runtime_source_patch_validation_rerun_report.json`

## Success Criteria

- 5000 runtime source patched records
- 12 component coverage
- final_score_only_record_count = 0
- root_files_moved = False
- runtime_publish_allowed = False
- config_write_allowed = False

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No Orders
- No Market Close
- No API key
- No Private endpoints
- No Signed requests
- No Live trading
- No runtime publish
- No config write
