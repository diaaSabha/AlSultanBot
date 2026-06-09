# r56.15-r3 — Public Ticker Price Source Normalization + Lifecycle PnL Integrity Repair

Paper Only / Public Market Data / No Credentials / No Orders

## Purpose

r56.15-r2 fixed immediate win/loss labeling by creating OPEN/CLOSED lifecycle observations, but live public ticker runs exposed a price-source mismatch: observations could open from a non-lastPrice field or legacy payload and close on lastPrice, creating unrealistic realized R and PnL.

r56.15-r3 repairs that methodology by enforcing normalized Binance 24hr ticker `lastPrice` as the only price source for both entry and exit.

## Key rules

- Entry price must use `lastPrice` only.
- Exit price must use `lastPrice` only.
- Raw ticker fields are audited: `lastPrice`, `openPrice`, `highPrice`, `lowPrice`, `weightedAvgPrice`, and `priceChangePercent`.
- Existing r56.15-r2 open observations without explicit source fields are quarantined and not migrated into realized PnL.
- Same-snapshot close is blocked.
- Minimum observation age is required before TP/SL evaluation.
- Abnormal price jumps are rejected before realized PnL can be recorded.
- Realized PnL is calculated only on normalized, integrity-passed CLOSED observations.

## Safety boundaries

- No credentials.
- No API key.
- No private endpoint.
- No signed request.
- No order endpoint.
- No paper order request.
- No real order request.
- No live trading.
- No runtime/config publish.

## Primary outputs

- `memory/auto_edge_discovery_engine_r56/r56_15_r3_dashboard_status.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_price_source_integrity_report.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_raw_ticker_price_source_audit.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_open_observations.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_closed_observations.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_lifecycle_events.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r3_price_integrity_rejections.csv`

## Commands

```powershell
python tools/audit_r56_15_r3_public_ticker_price_source_integrity.py
python -m unittest tests.test_public_ticker_price_source_integrity_r56_15_r3
python -u -m data.public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3 --overwrite-output --progress --once
python -m unittest discover -s tests
```

Runtime loop using Binance public ticker:

```powershell
.\.venv\Scripts\python.exe -u -m runtime.public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3 --loop --interval-seconds 60 --allow-public-network --ignore-dashboard-payload --progress
```
