# r56.15-r2 — Paper Signal Lifecycle + De-Dup + Position State Repair

Paper Only / Public Market Data / No Credentials / No Orders.

This step repairs the r56.15-r1 methodology flaw where signals were immediately marked as wins with `entry == exit`, and the same symbol was repeatedly counted across cycles and across multiple edges.

## Guarantees

- No API key input.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order request.
- No real order request.
- No live trading.
- Realized PnL is calculated only after an observation is CLOSED.

## Output files

- `memory/auto_edge_discovery_engine_r56/r56_15_r2_raw_signal_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r2_open_observations.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r2_closed_observations.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r2_lifecycle_events.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_r2_dashboard_status.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_r2_paper_signal_lifecycle_dedup_report.json`

## Local validation

```powershell
python tools/audit_r56_15_r2_paper_signal_lifecycle_dedup.py
python -m unittest tests.test_paper_signal_lifecycle_dedup_r56_15_r2
python -u -m data.paper_signal_lifecycle_dedup_r56_15_r2 --overwrite-output --progress --once --local-public-fallback
python -m unittest discover -s tests
```

## Clean runtime

```powershell
.\tools\start_r56_15_r2_lifecycle_pump_clean.ps1
```

Manual loop:

```powershell
.\.venv\Scripts\python.exe -u -m runtime.paper_signal_lifecycle_dedup_r56_15_r2 --loop --interval-seconds 60 --allow-public-network --ignore-dashboard-payload --progress
```

## Interpretation

- `raw_signal_record_count` counts raw signal candidates, including deduped candidates.
- `open_observation_count` counts active paper observations.
- `closed_observation_count` counts observations closed by TTL, TP, SL, or later observation rules.
- `portfolio_net_r_total` and `portfolio_paper_pnl_usd` are realized only from CLOSED observations.
