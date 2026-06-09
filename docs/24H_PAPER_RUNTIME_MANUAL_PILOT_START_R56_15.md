# r56.15 — 24h Paper Runtime Manual Pilot Start + Supervised Heartbeat

Purpose: start the approved 24h paper pilot manually, write local paper runtime status, supervised heartbeat, and paper pilot ledger outputs.

This step is the first controlled paper pilot start step. It remains paper-only and does not create paper orders, real orders, private requests, signed requests, API-key requests, or live trading.

## Key outputs

- `memory/auto_edge_discovery_engine_r56/r56_15_report.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_paper_runtime_pilot_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_15_supervised_heartbeat.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_pilot_health_snapshot.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_dashboard_status.json`
- `memory/auto_edge_discovery_engine_r56/r56_15_local_signal_input_probe.csv`

## Manual start command

```powershell
python -u -m data.paper_runtime_24h_manual_pilot_start_r56_15 --overwrite-output --progress --manual-start-pilot
```

## Optional local supervised loop

```powershell
python -u -m runtime.paper_runtime_supervised_heartbeat_r56_15 --manual-start-pilot --loop --interval-seconds 60
```

## Boundaries

- Paper only
- Public or local inputs only
- No real credentials
- No API keys
- No private endpoints
- No signed requests
- No order endpoint
- No paper order request
- No real order request
- No live trading
- No auto-start
