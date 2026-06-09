# r57.9 — Manual Controlled Paper Portfolio Start Package

## Purpose

r57.9 creates a manual controlled paper portfolio start state for the integrated portfolio:

- 2 SHORT edges
- 1 LONG hedge
- 80% SHORT risk budget
- 20% LONG hedge risk budget
- max paper capital: 10,000 USD
- max paper positions: 5

## Source

The primary source is r57.8-r1:

`memory/auto_edge_discovery_engine_r56/r57_8_r1_operator_approval_position_cap_correction_report.json`

r57.8-r1 corrected `max_paper_positions` from 3 to 5 and allowed the next manual start step.

## Continuation vs reset policy

r57.9 does **not** delete or reset previous observations.

It creates a new isolated r57.9 paper portfolio session and preserves all previous evidence. It does not carry forward legacy open positions from previous r56/r57 observation runs because the integrated portfolio has a different structure and a corrected position cap.

Required fields:

- `start_mode=NEW_SESSION_PRESERVE_HISTORY`
- `prior_artifacts_preserved=True`
- `previous_runtime_state_reset=False`
- `legacy_runtime_state_continued=False`
- `legacy_open_positions_carried_forward=False`
- `new_portfolio_session_created=True`

## Safety boundaries

- No real orders
- No live trading
- No network
- No runner execution
- No runtime activation
- No auto-start
