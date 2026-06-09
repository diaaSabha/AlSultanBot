# r60.18-HF4 — Official Single Dashboard Standard

This fixes dashboard fragmentation permanently.

Official dashboard path:
memory/official_dashboard/index.html

Official URL:
http://localhost:8765/memory/official_dashboard/index.html

Commands:
python tools/audit_official_dashboard_r60_18.py
python -m unittest tests.test_official_dashboard_r60_18
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy

Run the live sync bridge:
python -u -m data.official_dashboard_r60_18 --watch --interval 3 --progress

Run the web server:
python -m http.server 8765

Run r60.18 in another window:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24

Open ONLY:
http://localhost:8765/memory/official_dashboard/index.html

Legacy dashboard pages are redirected to the official dashboard.
