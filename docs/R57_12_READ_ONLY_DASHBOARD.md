# r57.12 Read-Only Dashboard

Purpose: provide a local browser dashboard for r57.12 Controlled Paper Portfolio Observation.

Scope:
- Read-only dashboard only.
- Reads r57.12/r57.11 artifacts from `memory/auto_edge_discovery_engine_r56`.
- Does not fetch market data.
- Does not write runtime payloads.
- Does not create paper order requests.
- Does not create real orders.
- Does not enable live trading.

Default port: `8183` to avoid conflict with the older r56.15-r4 dashboard on `8182`.

Commands:

```powershell
python tools/audit_r57_12_read_only_dashboard.py
python -m unittest tests.test_r57_12_read_only_dashboard
python -u -m dashboard.r57_12_read_only_dashboard --once --progress
python -u -m dashboard.r57_12_read_only_dashboard --serve --port 8183 --auto-open
```
