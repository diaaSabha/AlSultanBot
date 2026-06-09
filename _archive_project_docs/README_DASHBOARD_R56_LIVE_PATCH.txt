AlSultanBot Dashboard r56 Live Patch / Pre-r56.9

Apply this package over the current project root.

Validation commands:
  python tools/audit_dashboard_r56_live_patch.py
  python -m unittest tests.test_dashboard_r56_live_patch
  python -m unittest discover -s tests

Run dashboard:
  python -m dashboard.read_only_live_public_paper_dashboard_control_center --serve --port 8181 --open-browser

The dashboard auto-refreshes every 5 seconds and re-reads local paper ledgers/TTL/portfolio files on every page reload.
No credentials, no private endpoints, no signed requests, no orders, no live trading.
