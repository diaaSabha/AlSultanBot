AlSultanBot Dashboard r56 Patch
===============================

Purpose:
  Apply the dashboard patch before r56.9.

Files:
  dashboard/alsultan_r56_patch.py
  dashboard/read_only_live_public_paper_dashboard_control_center.py
  tools/audit_dashboard_r56_patch.py
  tests/test_dashboard_r56_patch.py
  docs/DASHBOARD_R56_PATCH.md

Run from project root:

  python tools/audit_dashboard_r56_patch.py
  python -m unittest tests.test_dashboard_r56_patch
  python -m unittest discover -s tests

Optional dashboard run:

  python -m dashboard.read_only_live_public_paper_dashboard_control_center --serve --port 8181 --open-browser

Safety:
  Read-only dashboard only. No credentials. No private endpoints. No signed requests.
  No paper orders. No real orders. No live trading.
