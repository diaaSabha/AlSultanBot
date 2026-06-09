# r57.11 — Controlled Public Paper Portfolio Signal Pump + Ledger Writer

Purpose: start one controlled paper signal-pump cycle for the integrated r57 portfolio: two SHORT edges plus one LONG hedge edge.

Boundaries:
- Public data only.
- Optional Binance public 24h ticker read only when `--allow-public-network` is supplied.
- No API keys, private endpoints, signed requests, account endpoints, or order endpoints.
- No real orders and no live trading.
- Writes paper ledger observations only; no paper order request objects are created.

Inputs:
- `r57_10_controlled_paper_portfolio_runtime_monitor_report.json`
- `r57_10_runtime_monitor_snapshot.json`
- `r57_9_paper_portfolio_runtime_state.json`

Outputs:
- `r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer_report.json`
- `r57_11_paper_portfolio_runtime_state.json`
- `r57_11_dashboard_status.json`
- `r57_11_raw_ticker_price_source_audit.csv`
- `r57_11_raw_signals.csv`
- `r57_11_accepted_signals.csv`
- `r57_11_signal_rejections.csv`
- `r57_11_open_positions.csv`
- `r57_11_paper_portfolio_ledger.csv`
- `r57_11_signal_pump_heartbeat.csv`
- `r57_11_safety_checks.csv`

Next step after PASS: r57.12 — 24h Controlled Paper Portfolio Observation / No Real Orders.
