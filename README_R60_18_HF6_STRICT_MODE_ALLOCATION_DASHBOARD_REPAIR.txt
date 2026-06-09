# r60.18-HF6 — Strict Mode + Allocation + Dashboard Repair

Fixes:
1. Allocation fixed to $29.40.
2. Observation entries disabled.
3. Runner enters only when strict pipeline_approved=True.
4. Dashboard mode is STRICT.
5. Entry Gate no longer displays UNKNOWN; it shows APPROVED, BLOCKED, or SIGNAL_ONLY.
6. Risk Monitor, Exit Engine, Calibration, Recent Trades, and Safety Locks stay in official dashboard.

Critical reset:
Existing OBSERVATION positions must be quarantined/reset before restarting strict mode.

Commands:
python tools/audit_r60_18_hf6_strict_dashboard_repair.py
python -m unittest tests.test_r60_18_hf6_strict_dashboard_repair
python -u -m data.virtual_paper_observation_runner_r60_18 --reset-state
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy

Run:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24
python -u -m data.official_dashboard_r60_18 --watch --interval 5 --progress
python -m http.server 8765

Open:
http://localhost:8765/memory/official_dashboard/index.html
