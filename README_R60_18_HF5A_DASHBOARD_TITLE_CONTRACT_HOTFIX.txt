# r60.18-HF5a — Dashboard Title Contract Hotfix

Fixes only the exact required dashboard title contract string:
Official Al Sultan Trading Dashboard

No runtime logic changes.

Commands:
python tools/audit_official_dashboard_r60_18.py
python -m unittest tests.test_official_dashboard_r60_18
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy
python -u -m data.official_dashboard_r60_18 --watch --interval 5 --progress
