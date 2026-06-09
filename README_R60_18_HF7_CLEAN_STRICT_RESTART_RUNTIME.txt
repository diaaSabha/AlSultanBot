# r60.18-HF7 — Clean Strict Restart Runtime

Fixes the remaining real problem:
- old OBSERVATION state/ledgers are archived during reset.
- runner is STRICT only.
- allocation is $29.40.
- risk heat is computed from $29.40, not from $892.50.
- no observation entry is possible.
- if strict approvals = 0, no position opens.
- dashboard keeps Risk Monitor, Exit Engine, Calibration, Trade History, Safety Locks.

Commands:
python tools/audit_r60_18_hf7_clean_strict_restart.py
python -m unittest tests.test_r60_18_hf7_clean_strict_restart

Clean reset:
python -u -m data.virtual_paper_observation_runner_r60_18 --reset-state

Install official dashboard:
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy

Run strict:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24 --strict-only --allocation-usd 29.4 --progress *> memory\logs\r60_18_24h.log

Dashboard sync:
python -u -m data.official_dashboard_r60_18 --watch --interval 5 --progress

Server:
python -m http.server 8765

Open:
http://localhost:8765/memory/official_dashboard/index.html
