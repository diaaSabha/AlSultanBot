# r60.17 — Institutional Continuous Runner 24/7

This patch implements the requested 24/7 virtual runner with:
- Virtual capital: 10000 USD.
- Live dashboard JSON:
  memory/institutional_runner_v2/r60_17_latest_runtime_status.json
  memory/institutional_runner_v2/r60_17_dashboard_latest/latest_runtime_status.json
- Session ledger:
  memory/institutional_runner_v2/r60_17_session_ledger.csv
- Trade ledger:
  memory/institutional_runner_v2/r60_17_trade_ledger.csv
- State persistence:
  memory/institutional_runner_v2/r60_17_runner_state.json

Important design decision:
- r60.17 does NOT run r60.14 directly.
- Reason: r60.15 selected BNBUSDT but r60.14 opened BTCUSDT.
- r60.17 consumes the r60.15 HF3 candidate directly and opens/monitors only that candidate in virtual paper mode.

Run commands:
python tools/audit_r60_17_continuous_runner.py
python -m unittest tests.test_continuous_runner_r60_17
python -u -m data.institutional_continuous_runner_r60_17 --reset-state
python -u -m data.institutional_continuous_runner_r60_17 --progress --allow-public-network --max-cycles 3 --no-sleep

24/7 run:
python -u -m data.institutional_continuous_runner_r60_17 --progress --allow-public-network

Monitor dashboard:
Get-Content memory\institutional_runner_v2\r60_17_dashboard_latest\latest_runtime_status.json

Safety locks:
- No API key.
- No private endpoint.
- No signed request.
- No order endpoint.
- No paper order request.
- No real order.
- No live trading.
