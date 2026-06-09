r57.12 Dashboard Total/Open PnL Split Patch

Install:
  Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_12_Dashboard_Total_Open_PnL_Split_Patch.zip" -DestinationPath . -Force

Run:
  python tools/audit_r57_12_dashboard_total_open_pnl_split_patch.py
  python -m unittest tests.test_r57_12_dashboard_total_open_pnl_split_patch
  python -u -m dashboard.r57_12_read_only_dashboard --once --progress
  python -u -m dashboard.r57_12_read_only_dashboard --serve --port 8183 --auto-open

This is a read-only display patch only.
