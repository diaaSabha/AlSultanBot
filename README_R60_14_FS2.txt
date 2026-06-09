# AlSultanBot r60.14-FS2

Full Suite Compatibility Cleanup:
- Restore requirements-*.txt files for old static audits.
- Add r59 legacy public API shims for old tests that import outdated symbols.

This does NOT change:
- r60.14 runtime logic
- exit engine
- entry engine
- strategy logic
- network behavior
- private/signed/order endpoints
- real orders
- live trading

Install:
Copy these folders into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Commands:
python -m unittest tests.test_restore_requirements_and_r59_legacy_api_compat
python tools/restore_requirements_and_r59_legacy_api_compat.py --dry-run
python tools/restore_requirements_and_r59_legacy_api_compat.py --apply
python -m unittest discover -s tests

Manifest:
memory/institutional_runner_v2/r60_14_fs2_requirements_r59_compat_manifest.json
