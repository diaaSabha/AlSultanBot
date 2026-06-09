# Root Runbook Archive Compatibility Repair

## Purpose

The previous root organization moved `STEP_*`, `RUN_CLEANFULL_*`, and `requirements-*` files out of the project root. Several historical static audits still require those files at root, so the full test suite fails with `FILE_EXISTS`.

This repair restores compatibility copies to the project root while preserving the organized archive in:

`docs/project_runbooks_archive`

## Safety

- Does not touch runtime directories.
- Does not modify research logic.
- Does not modify tests.
- Does not enable execution.
- Does not publish runtime/config.
- Keeps archive copies.

## Command

```powershell
python tools\audit_root_runbook_archive_compatibility.py
python -m unittest tests.test_root_runbook_archive_compatibility -v
python tools\repair_project_root_archive_compatibility.py --progress
python -m unittest discover -s tests
```
