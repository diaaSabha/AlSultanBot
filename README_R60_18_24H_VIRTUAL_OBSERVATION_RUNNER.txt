# r60.18 — 24H Virtual Paper Observation Runner + Live Dashboard

Purpose:
- Run a 24h virtual paper observation on 10000 USD.
- Keep strict r60.15 approval attribution.
- If strict rejects but a strong candidate exists, open an OBSERVATION trade anyway and label it:
  OBSERVATION_STRICT_BLOCKED_ATTRIBUTION
- This answers: did r60.4-r2 protect us or block profitable opportunities?

Outputs:
- memory/institutional_runner_v2/r60_18_latest_runtime_status.json
- memory/institutional_runner_v2/r60_18_dashboard_latest/latest_runtime_status.json
- memory/institutional_runner_v2/r60_18_session_ledger.csv
- memory/institutional_runner_v2/r60_18_trade_ledger.csv
- memory/institutional_runner_v2/r60_18_strict_vs_observation_attribution.csv
- memory/institutional_runner_v2/r60_18_daily_report.json

Safety:
- Public Binance only.
- No API key.
- No private endpoint.
- No signed request.
- No order endpoint.
- No paper order request.
- No real order.
- No live trading.

Commands:
python tools/audit_r60_18_virtual_observation_runner.py
python -m unittest tests.test_virtual_paper_observation_runner_r60_18
python -u -m data.virtual_paper_observation_runner_r60_18 --reset-state
python -u -m data.virtual_paper_observation_runner_r60_18 --progress --allow-public-network --max-cycles 3 --no-sleep

24H:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24

Dashboard:
Get-Content memory\institutional_runner_v2\r60_18_dashboard_latest\latest_runtime_status.json
