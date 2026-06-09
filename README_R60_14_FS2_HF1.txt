# r60.14-FS2-HF1

Fixes the FS2 targeted-test error:
AttributeError: module tools.restore_requirements_and_r59_legacy_api_compat has no attribute patch_module

Install:
Copy the included folders into project root and overwrite existing FS2 files.

Commands:
python -m unittest tests.test_restore_requirements_and_r59_legacy_api_compat
python tools/restore_requirements_and_r59_legacy_api_compat.py --dry-run
python tools/restore_requirements_and_r59_legacy_api_compat.py --apply
python -m unittest discover -s tests
