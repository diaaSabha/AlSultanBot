# r57.5 — LONG/SHORT Shadow Portfolio Observation

Version: `0.45.7.57-r57.5`

## Purpose

r57.5 consumes the approved r57.4 LONG/SHORT hedge replay and creates a local shadow observation package for the selected LONG hedge plus the existing SHORT edges.

The step does not start paper runtime. It does not fetch market data. It does not create any order request. It does not activate the LONG hedge. It only prepares and validates shadow-observation artifacts from approved r57.4 outputs.

## Main source artifacts

- `r57_4_long_short_portfolio_hedge_replay_report.json`
- `r57_4_portfolio_replay_timeline.csv`
- `r57_3_selected_long_counter_edge.csv`

## Main output artifacts

- `r57_5_long_short_shadow_portfolio_observation_report.json`
- `r57_5_shadow_portfolio_observations.csv`
- `r57_5_shadow_observation_windows.csv`
- `r57_5_shadow_portfolio_state.csv`
- `r57_5_shadow_hedge_health.csv`
- `r57_5_shadow_drawdown_guard_status.csv`
- `r57_5_safety_review.csv`
- `r57_5_shadow_observation_contract.json`

## Pass conditions

- r57.4 source report is loaded and passed.
- r57.4 hedge replay passed.
- The selected LONG candidate remains present.
- Shadow observation count is sufficient.
- The LONG overlay event count is non-zero.
- Drawdown reduction is preserved.
- Net-R preservation is preserved.
- Safety boundaries remain clean.

## Safety boundaries

- No orders.
- No live trading.
- No public network execution.
- No private endpoints.
- No signed requests.
- No runtime activation.
- No parameter tuning.
- No sizing modification.
