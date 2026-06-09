# AlSultanBot r60.14-FS1 — Archive Docs Restore

Purpose:
Fix full-suite compatibility where old audits expect root-level install/run docs,
while the files are currently stored under `_archive_project_docs`.

This patch does not change:
- runtime logic
- strategy logic
- exit engine
- entry engine
- config publishing
- network behavior
- paper/real orders

Install:
Copy the included folders into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Commands:
python -m unittest tests.test_restore_archived_project_docs_for_full_suite
python tools/restore_archived_project_docs_for_full_suite.py --dry-run
python tools/restore_archived_project_docs_for_full_suite.py --apply --restore-all-root-docs
python -m unittest discover -s tests

Manifest:
memory/institutional_runner_v2/r60_14_fs1_archive_docs_restore_manifest.json
