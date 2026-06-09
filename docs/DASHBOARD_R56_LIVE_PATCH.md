# Dashboard r56 Live Edge Portfolio Patch

This patch upgrades the read-only AlSultanBot dashboard before r56.9.
It adds a full `AlSultanBot Paper Trading Dashboard v0.45.7` section with:

- 5-second auto refresh using `location.reload()`.
- Header with Paper Mode badge and optional Live Mode badge only if a manifest ever marks live trading true.
- Four metric cards: Total Signals, Portfolio Win Rate, Net R, P&L.
- Edge #1 and Edge #2 cards with monitoring tier, OOS baseline, live WR, signals, Net R, consecutive losses, and mechanism.
- Inline SVG cumulative Net R chart with Edge #1, Edge #2, and combined dashed line.
- TTL health bars and breach thresholds.
- ROI projection using $200 risk per trade and $20,000 paper equity.
- System alerts for consecutive losses, win-rate floors, TTL watch/warning/deprecated.
- Recent signals table.

Data sources:

- `memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7/r55_7_controlled_paper_observation_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_paper_edge2_observation_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_ttl_enrollment_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_portfolio_manifest.json`

Safety: read-only only. No credentials, no private endpoints, no signed requests, no paper orders, no real orders, no live trading.
