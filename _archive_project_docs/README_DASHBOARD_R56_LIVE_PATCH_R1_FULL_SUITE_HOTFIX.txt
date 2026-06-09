AlSultanBot Dashboard r56 Live Auto-Refresh r1 Full-Suite Hotfix

Apply this package over the project root.

Commands:
python tools/audit_dashboard_r56_live_patch.py
python -m unittest tests.test_dashboard_r56_live_patch
python -m unittest tests.test_dashboard_r56_patch
python tools/apply_expanded_telemetry_write_csv_hotfix.py
python tools/audit_expanded_telemetry_write_csv_hotfix.py
python -m unittest discover -s tests

Run dashboard:
python -m dashboard.read_only_live_public_paper_dashboard_control_center --serve --port 8181 --open-browser

Paper-only/read-only. No credentials, no private endpoints, no signed requests, no orders, no live trading.
