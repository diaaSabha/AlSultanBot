# Dashboard r56 Live Auto-Refresh r1 Full-Suite Hotfix

This patch keeps the complete r56 live dashboard and adds compatibility with the first dashboard r56 patch tests.

Changes:
- `load_r56_data()` now returns both the new keys and legacy aliases:
  - `edge1_signals` and `e1_signals`
  - `edge2_signals` and `e2_signals`
  - `ttl_rows` and `ttl`
  - `portfolio_manifest` and `manifest`
- The rendered block includes the legacy anchor `id="r56-portfolio"` while preserving `id="r56-live-dashboard"`.
- Empty state includes the legacy text markers required by the old tests.
- Adds an idempotent one-line hotfix tool for `expanded_telemetry_component_calibration_rerun.py` to create the output directory before CSV writes.

Safety:
- Read-only dashboard.
- No credentials.
- No private endpoints.
- No signed requests.
- No paper orders.
- No real orders.
- No live trading.
