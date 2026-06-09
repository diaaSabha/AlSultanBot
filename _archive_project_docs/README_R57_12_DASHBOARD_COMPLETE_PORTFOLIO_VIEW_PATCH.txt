r57.12 Dashboard Complete Portfolio View Patch

Install:
  Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_12_Dashboard_Complete_Portfolio_View_Patch.zip" -DestinationPath . -Force

Validate:
  python tools/audit_r57_12_dashboard_complete_portfolio_view_patch.py
  python -m unittest tests.test_r57_12_dashboard_complete_portfolio_view_patch
  python -u -m dashboard.r57_12_read_only_dashboard --once --progress

Serve:
  python -u -m dashboard.r57_12_read_only_dashboard --serve --port 8183 --auto-open

This patch is read-only and visual/aggregation-only.
