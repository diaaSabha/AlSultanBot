# r56.15-r1 — Live Public Paper Signal Pump + Ledger Writer

Scope: Paper Only / Public Market Data Read / No Credentials / No Orders.

This step repairs the operational gap discovered after r56.15: the 24h pilot heartbeat was alive, but the paper ledger remained empty because no signal pump was feeding observations into `r56_15_paper_runtime_pilot_ledger.csv`.

## What this step does

- Reads r56.15 pilot state.
- Confirms r56.14/r56.15 manual pilot is active.
- Reads edge policies from r56.6 when available; otherwise uses the two official r56 edge defaults.
- Reads market snapshots from a local dashboard payload, local CSV, optional Binance public ticker read, or deterministic local fallback.
- Evaluates Edge #1 and Edge #2 each cycle.
- Appends paper-only observations to:
  - `memory/auto_edge_discovery_engine_r56/r56_15_paper_runtime_pilot_ledger.csv`
  - `memory/auto_edge_discovery_engine_r56/r56_15_r1_signal_pump_ledger.csv`
- Updates:
  - `r56_15_dashboard_status.json`
  - `r56_15_supervised_heartbeat.json`
  - `r56_15_r1_live_public_paper_signal_pump_report.json`

## Boundaries

The module never creates orders and never uses credentials.

Hard false flags:

- `api_key_required=False`
- `private_endpoint_used=False`
- `signed_request_used=False`
- `order_endpoint_used=False`
- `paper_order_request_created=False`
- `real_order_request_created=False`
- `real_order_submitted=False`
- `live_trading=False`

## Recommended validation

```powershell
python tools/audit_r56_15_r1_live_public_paper_signal_pump.py
python -m unittest tests.test_live_public_paper_signal_pump_r56_15_r1
python -u -m data.live_public_paper_signal_pump_r56_15_r1 --overwrite-output --progress --once --local-public-fallback
python -m unittest discover -s tests
```

## Running the pump loop

Use only after the validation above passes:

```powershell
.\.venv\Scripts\python.exe -u -m runtime.live_public_paper_signal_pump_r56_15_r1 --loop --interval-seconds 60 --local-public-fallback --progress
```

Optional public network read is explicit and still public-only:

```powershell
.\.venv\Scripts\python.exe -u -m runtime.live_public_paper_signal_pump_r56_15_r1 --loop --interval-seconds 60 --allow-public-network --progress
```
