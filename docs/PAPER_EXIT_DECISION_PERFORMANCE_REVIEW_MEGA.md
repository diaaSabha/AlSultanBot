# Step r13.30-r1 — Paper Exit Decision Simulation + Realized PnL Performance Review + No-Close Order Freeze

## Purpose

Simulate paper exit decisions and calculate realized paper PnL performance from monitored paper positions.

This step is exit simulation and performance review only. It must not create paper close orders, market close orders, submitted orders, real orders, runtime publication, or config writes.

## Inputs

- `memory/paper_position_lifecycle_monitor_mega/paper_position_lifecycle_monitor_mega_report.json`
- `memory/paper_position_lifecycle_monitor_mega/paper_position_lifecycle_records.csv`

## Outputs

- `paper_exit_decision_records.csv`
- `paper_exit_decision_readback.csv`
- `paper_trading_performance_buckets.csv`
- `paper_exit_no_close_safety_reconciliation.csv`
- `paper_exit_decision_performance_review_mega_report.json`

## Performance Metrics

- Realized paper PnL
- Win rate
- Profit factor
- Average R
- Max drawdown proxy
- Fees
- Symbol/timeframe/state/exit-reason bucket attribution

## Governance

- Real Data Only
- Virtual Trader Only
- Exit Decision Simulation Only
- Realized Paper PnL Review Only
- No Close Orders
- No Real Orders
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Runtime Publish
- No Config Write


## r1 Repair

All monitored positions receive a simulated exit decision and all wins/losses are included in realized PnL. Exit quality is diagnostic only and must not exclude losing trades from the performance review.
