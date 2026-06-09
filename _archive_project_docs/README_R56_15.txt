AlSultanBot r56.15 — 24h Paper Runtime Manual Pilot Start + Supervised Heartbeat

Apply package contents into project root, then run:

python tools/audit_r56_15_paper_runtime_manual_pilot_start.py
python -m unittest tests.test_paper_runtime_manual_pilot_start_r56_15
python -u -m data.paper_runtime_24h_manual_pilot_start_r56_15 --overwrite-output --progress --manual-start-pilot
python -m unittest discover -s tests

This step starts the paper pilot only when --manual-start-pilot is explicitly passed.
It writes local heartbeat, dashboard status, health snapshot, and paper pilot ledger files.
It does not create paper orders, real orders, real credentials, private endpoints, signed requests, or live trading.
