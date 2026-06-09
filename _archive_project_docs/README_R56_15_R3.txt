r56.15-r3 — Public Ticker Price Source Normalization + Lifecycle PnL Integrity Repair
Paper Only / Public Market Data / No Credentials / No Orders

INSTALL:
Extract this ZIP over the project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

VALIDATION:
python tools/audit_r56_15_r3_public_ticker_price_source_integrity.py
python -m unittest tests.test_public_ticker_price_source_integrity_r56_15_r3
python -u -m data.public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3 --overwrite-output --progress --once
python -m unittest discover -s tests

RUNTIME:
.\.venv\Scripts\python.exe -u -m runtime.public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3 --loop --interval-seconds 60 --allow-public-network --ignore-dashboard-payload --progress

MONITOR:
Get-Content memory\auto_edge_discovery_engine_r56\r56_15_r3_dashboard_status.json
Get-Content memory\auto_edge_discovery_engine_r56\r56_15_r3_raw_ticker_price_source_audit.csv -Tail 20
Get-Content memory\auto_edge_discovery_engine_r56\r56_15_r3_price_integrity_rejections.csv -Tail 30
Get-Content memory\auto_edge_discovery_engine_r56\r56_15_r3_open_observations.csv
Get-Content memory\auto_edge_discovery_engine_r56\r56_15_r3_closed_observations.csv

Expected behavior:
- entry_source_field=lastPrice
- exit_source_field=lastPrice
- no same-snapshot realized PnL
- no abnormal jump realized PnL
- no orders and no live trading
