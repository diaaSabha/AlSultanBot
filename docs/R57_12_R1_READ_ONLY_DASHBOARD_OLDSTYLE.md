# r57.12-r1 Read-Only Dashboard Old-Style

Purpose: replace the confusing r57 dashboard with a dashboard that matches the previous r56 24-hour lifecycle dashboard layout while reading r57.12-r1 artifacts only.

Source artifacts:
- `memory/auto_edge_discovery_engine_r56/r57_12_r1_dashboard_status.json`
- `memory/auto_edge_discovery_engine_r56/r57_12_r1_24h_lifecycle_ttl_repair_report.json`
- `memory/auto_edge_discovery_engine_r56/r57_12_r1_open_positions.csv`
- `memory/auto_edge_discovery_engine_r56/r57_12_r1_closed_positions.csv`
- `memory/auto_edge_discovery_engine_r56/r57_12_r1_rejections.csv`
- `memory/auto_edge_discovery_engine_r56/r57_12_r1_price_source_audit.csv`

Displayed sections match the previous 24h dashboard:
- Closed Observations
- Win Rate
- Net R
- Paper PnL
- Market Source
- Price Integrity
- Execution Locks
- Recent Net-R Curve
- Edge Breakdown
- Symbol Breakdown
- Open Observations
- Recent Closed Observations
- Recent Price Integrity / Signal Rejections
- Raw Ticker Source Audit
- Source Status JSON Snapshot

Lifecycle behavior displayed:
- Position TTL = 5 cycles
- Minimum close age = 2 cycles
- Continuous refill = enabled

Safety boundaries:
- Read-only dashboard
- No payload writer
- No market data fetch by dashboard
- No order endpoints
- No paper order request objects
- No real orders
- No live trading
