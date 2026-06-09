r56.15-r1 — Live Public Paper Signal Pump + Ledger Writer
Paper Only / Public Market Data Read / No Credentials / No Orders

INSTALL:
Copy package folders into project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

VALIDATION COMMANDS:
python tools/audit_r56_15_r1_live_public_paper_signal_pump.py
python -m unittest tests.test_live_public_paper_signal_pump_r56_15_r1
python -u -m data.live_public_paper_signal_pump_r56_15_r1 --overwrite-output --progress --once --local-public-fallback
python -m unittest discover -s tests

AFTER APPROVAL, RUN SIGNAL PUMP LOOP:
.\.venv\Scripts\python.exe -u -m runtime.live_public_paper_signal_pump_r56_15_r1 --loop --interval-seconds 60 --local-public-fallback --progress

OPTIONAL PUBLIC NETWORK READ, PUBLIC ENDPOINT ONLY:
.\.venv\Scripts\python.exe -u -m runtime.live_public_paper_signal_pump_r56_15_r1 --loop --interval-seconds 60 --allow-public-network --progress

OUTPUTS:
memory\auto_edge_discovery_engine_r56\r56_15_paper_runtime_pilot_ledger.csv
memory\auto_edge_discovery_engine_r56\r56_15_r1_signal_pump_ledger.csv
memory\auto_edge_discovery_engine_r56\r56_15_r1_live_public_paper_signal_pump_report.json
memory\auto_edge_discovery_engine_r56\r56_15_dashboard_status.json
memory\auto_edge_discovery_engine_r56\r56_15_supervised_heartbeat.json
memory\auto_edge_discovery_engine_r56\r56_15_r1_market_snapshot.csv

BOUNDARIES:
No API keys.
No private endpoints.
No signed requests.
No order endpoints.
No paper order requests.
No real order requests.
No real order submission.
No live trading.
