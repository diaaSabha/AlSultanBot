# Dashboard r56 Patch — Edge Portfolio Performance Panel

This package applies the r56 dashboard patch before r56.9.

## Runtime changes

Adds:

- `dashboard/alsultan_r56_patch.py`

Modifies:

- `dashboard/read_only_live_public_paper_dashboard_control_center.py`

The original dashboard logic is preserved. The control center imports the patch helper and calls `patch_dashboard_html()` after `build_dashboard_html()`.

## Data sources read

- `memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7/r55_7_controlled_paper_observation_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_paper_edge2_observation_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_ttl_enrollment_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_portfolio_manifest.json`

Missing ledger files are allowed and display as pending/no signals.

## Safety boundaries

- Read-only dashboard patch.
- No API keys.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order requests.
- No real order requests.
- No live trading.
- No runtime publish.

## UI changes

The injected r56 block includes:

- Portfolio metric cards.
- Edge #1 card and TTL bar.
- Edge #2 card and TTL bar.
- ROI projection.
- System alerts.
- Recent signals table.

Auto-refresh is changed from heartbeat-only fetch to full `location.reload()` every 5 seconds.
