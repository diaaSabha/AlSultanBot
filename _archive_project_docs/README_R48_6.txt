
AlSultanBot Mega Step r48.6 — Online Shadow Learning

Apply over the locally approved r48.5 project root.

Commands:
python tools/audit_r48_6_online_shadow_learning.py
python -m unittest tests.test_online_shadow_learning
python -u -m data.online_shadow_learning_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

Expected decision:
ONLINE_SHADOW_LEARNING_READY_FOR_SHADOW_INTEGRATION_REVIEW

This package is shadow-only: it learns from closed trade outcomes and emits diagnostics only.
