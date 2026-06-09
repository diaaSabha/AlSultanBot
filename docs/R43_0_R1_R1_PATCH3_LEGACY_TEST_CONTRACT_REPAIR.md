# Mega Step r43.0-r1-r1 patch3 — Legacy r43 Test Contract Repair

Scope: repair legacy r43 unit-test contract compatibility only.

Patch3 changes:
- Infers `project_root` from `output_dir` when old tests seed `<tmp>/memory` but do not pass `project_root`.
- Treats explicit public evidence fields in the r42 source report as authoritative:
  - `network_used=True` => public evidence present.
  - `network_used=False` => offline/public evidence unavailable and r43 must hold.
- Supports legacy r42 field names such as `candidate_freeze_decision` and `controlled_micro_sizing_candidate_frozen`.
- Keeps hard governance locks false: no credentials, private endpoints, signed requests, orders, live trading, candidate activation, runtime publish, or config write.

This patch is not a trading upgrade and does not activate paper/live trading.
