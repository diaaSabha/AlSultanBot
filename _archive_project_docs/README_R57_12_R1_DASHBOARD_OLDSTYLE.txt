AlSultanBot r57.12-r1 Old-Style Read-Only Dashboard

This package replaces the r57.12-r1 dashboard view with the same layout style used in the previous r56.15-r3/r56.15-r4 24-hour dashboard.

Commands:
python tools/audit_r57_12_r1_read_only_dashboard_oldstyle.py
python -m unittest tests.test_r57_12_r1_read_only_dashboard_oldstyle
python -u -m dashboard.r57_12_r1_read_only_dashboard --once --progress
python -u -m dashboard.r57_12_r1_read_only_dashboard --serve --port 8184 --auto-open --progress

Read-only only. No market fetch. No payload writer. No orders. No live trading.
