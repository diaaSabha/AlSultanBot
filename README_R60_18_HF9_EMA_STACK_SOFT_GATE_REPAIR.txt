# r60.18-HF9 — TRUE EMA Stack Soft Gate Repair

Purpose:
- Patch r60.4-r2 so 5m TRUE_EMA_STACK_NOT_BULLISH is no longer a hard entry blocker.
- Convert it into TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING.
- Keep STRICT runner unchanged.
- Keep all safety locks: public only, paper only, no orders, no live trading.

Why:
Latest r60.4-r2 showed BNBUSDT blocked only by TRUE_EMA_STACK_NOT_BULLISH while signal/book/taker/regime were supportive. This tests the operator hypothesis without enabling observation mode.

Commands:
python tools/apply_r60_18_hf9_ema_stack_soft_gate_repair.py
python tools/audit_r60_18_hf9_ema_stack_soft_gate_repair.py
python -m unittest tests.test_r60_18_hf9_ema_stack_soft_gate_repair

Then restart the strict runner cleanly:
python -u -m data.virtual_paper_observation_runner_r60_18 --reset-state
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy

Run:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24 --strict-only --allocation-usd 29.4 --progress *> memory\logs\r60_18_24h.log

Dashboard:
python -u -m data.official_dashboard_r60_18 --watch --interval 5 --progress
python -m http.server 8765
http://localhost:8765/memory/official_dashboard/index.html
