# r60.18-HF2 — Legacy Dashboard Data Bridge

This bridges r60.18 live output into the existing Legacy Public-Paper Dashboard JSON sources.

It does not replace the old dashboard HTML. It discovers old legacy dashboard HTML files and updates the JSON files they fetch.

Commands:
python tools/audit_r60_18_legacy_dashboard_data_bridge.py
python -m unittest tests.test_r60_18_legacy_dashboard_data_bridge
python -u -m data.r60_18_legacy_dashboard_data_bridge --discover-only --progress
python -u -m data.r60_18_legacy_dashboard_data_bridge --watch --interval 3 --progress

Keep r60.18 running in another PowerShell:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24

Keep the old dashboard server running:
python -m http.server 8765

Then refresh the old Legacy Public-Paper Dashboard page.
