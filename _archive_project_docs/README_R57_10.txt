AlSultanBot r57.10 — Controlled Paper Portfolio Runtime Monitor
Monitor integrated 2 SHORT + 1 LONG hedge paper portfolio runtime
No Real Orders / No Live Trading

Install:
  Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_10_Controlled_Paper_Portfolio_Runtime_Monitor_Package.zip" -DestinationPath . -Force

Run:
  python tools/audit_r57_10_controlled_paper_portfolio_runtime_monitor.py
  python -m unittest tests.test_autoedge_controlled_paper_portfolio_runtime_monitor_r57_10
  python -u -m data.autoedge_controlled_paper_portfolio_runtime_monitor_r57_10 --overwrite --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5
  python -m unittest discover -s tests

Scope:
  r57.10 is monitor-only. It reads r57.9 runtime state, creates monitor snapshots and safety checks, and keeps runner/signal pump/network/order/live trading disabled.
