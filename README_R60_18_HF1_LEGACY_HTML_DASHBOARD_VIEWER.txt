# r60.18-HF1 — Legacy HTML Live Dashboard Viewer

This patch creates a real browser page styled like the old public-paper dashboard.

Commands:
python tools/audit_r60_18_legacy_html_dashboard_viewer.py
python -m unittest tests.test_r60_18_legacy_html_dashboard_viewer
python -u -m data.r60_18_legacy_html_dashboard_viewer --install

Start local server from project root:
python -m http.server 8765

Open in browser:
http://localhost:8765/memory/institutional_runner_v2/r60_18_dashboard_latest/index.html

Run r60.18 in another PowerShell:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24

The HTML auto-refreshes every 3 seconds from:
memory/institutional_runner_v2/r60_18_dashboard_latest/latest_runtime_status.json
