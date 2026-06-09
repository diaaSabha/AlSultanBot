# AlSultanBot r56.15-r4 — Dedicated r56.15-r3 Read-Only Dashboard

## Scope

This step adds a dedicated browser dashboard for the existing r56.15-r3 public paper lifecycle observation pump.

It is a read-only UI. It does not start, stop, or control the pump. It does not fetch market data. It does not write any runtime payload. It reads only the r56.15-r3 memory artifacts.

## Source files read

- `memory/auto_edge_discovery_engine_r56/r56_15_r3_dashboard_status.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_open_observations.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_closed_observations.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_price_integrity_rejections.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_raw_ticker_price_source_audit.csv`

## Locked boundaries

- No API key.
- No private endpoint.
- No signed request.
- No order endpoint.
- No paper order request.
- No real order request.
- No real order submission.
- No live trading.
- No runtime publish.
- No config write.
- No public market data fetch by the dashboard.
- No market source override.
- No payload writer.

## Port

Default local-only port: `8182`

## Validation order

```powershell
python tools/audit_r56_15_r4_read_only_dashboard.py
python -m unittest tests.test_r56_15_r4_read_only_dashboard
python -u -m dashboard.r56_15_r3_read_only_dashboard --once
python -m unittest discover -s tests
```

## Run

Keep the r56.15-r3 pump running. In a second terminal, run:

```powershell
.\.venv\Scripts\python.exe -u -m dashboard.r56_15_r3_read_only_dashboard --serve --port 8182 --auto-open
```

Or open manually:

```powershell
Start-Process "http://127.0.0.1:8182/"
```

## Expected once output

- `r56_15_r4_status=R56_15_R4_READ_ONLY_DASHBOARD_COMPLETED`
- `r56_15_r4_decision=R56_15_R4_READ_ONLY_DASHBOARD_READY_NO_PAYLOAD_WRITER_NO_MARKET_OVERRIDE`
- `dashboard_read_only=True`
- `payload_writer_enabled=False`
- `market_data_fetch_enabled=False`
- `market_source_override_enabled=False`
- `network_used=False`
- `paper_order_request_created=False`
- `real_order_request_created=False`
- `real_order_submitted=False`
- `live_trading=False`
