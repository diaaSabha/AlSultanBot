# Step r13.11-r1 — Root Archive Compatibility Repair

Run this after r13.11 moved root runbooks into `docs/project_runbooks_archive` and historical audits failed with `FILE_EXISTS`.

```powershell
python tools\audit_root_runbook_archive_compatibility.py
python -m unittest tests.test_root_runbook_archive_compatibility -v
python tools\repair_project_root_archive_compatibility.py --progress
python -m unittest discover -s tests
```

Expected:

```text
root_archive_compatibility_repair_status=ROOT_ARCHIVE_COMPATIBILITY_REPAIR_COMPLETED
root_archive_compatibility_repair_decision=ROOT_ARCHIVE_COMPATIBILITY_REPAIR_READY_FOR_TEST_RERUN
restored_count>0
archive_preserved=True
runtime_dirs_touched=False
runtime_publish_allowed=False
config_write_allowed=False
```

Do not rerun the old r13.11 archive move until the archive behavior is changed to copy-only.
