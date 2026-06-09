AlSultanBot r57.4 — LONG/SHORT Portfolio Hedge Replay
Version: 0.45.7.57-r57.4

Install from project root:
Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_4_LONG_SHORT_Portfolio_Hedge_Replay_Package.zip" -DestinationPath . -Force

Run:
python tools/audit_r57_4_long_short_portfolio_hedge_replay.py
python -m unittest tests.test_autoedge_long_short_portfolio_hedge_replay_r57_4
python -u -m data.autoedge_long_short_portfolio_hedge_replay_r57_4 --overwrite --progress
python -m unittest discover -s tests

This package is diagnostic only. It creates no orders and does not activate live trading.
