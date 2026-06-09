
AlSultanBot r57.12 Dashboard Win Rate Clarity Patch

Commands:
python tools/audit_r57_12_dashboard_winrate_clarity_patch.py
python -m unittest tests.test_r57_12_dashboard_winrate_clarity_patch
python -u -m dashboard.r57_12_read_only_dashboard --once --progress
python -u -m dashboard.r57_12_read_only_dashboard --serve --port 8183 --auto-open
