# r60.18-HF5 — Institutional Official Dashboard Spec

Implements the attached institutional dashboard specification:
1. System Status
2. Current Position
3. Session Performance
4. Market & Regime
5. Entry Gate Status
6. Exit Engine State
7. Risk Monitor
8. Recent Trades
9. Calibration Status
10. Safety Locks

Single official dashboard only:
memory/official_dashboard/index.html

Official JSON:
memory/official_dashboard/latest_runtime_status.json

Commands:
python tools/audit_official_dashboard_r60_18.py
python -m unittest tests.test_official_dashboard_r60_18
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy
python -u -m data.official_dashboard_r60_18 --watch --interval 5 --progress

Server:
python -m http.server 8765

Open:
http://localhost:8765/memory/official_dashboard/index.html
