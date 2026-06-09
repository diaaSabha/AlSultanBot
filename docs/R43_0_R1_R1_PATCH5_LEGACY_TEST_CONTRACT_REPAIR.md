# r43.0-r1-r1 patch5 — Legacy r43 Test Contract Repair

This patch replaces the legacy failing test file itself and keeps the runtime safety locks closed.

Scope:
- Repair `tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py`.
- Keep public evidence accounting local/report-only.
- Keep all real credentials, private endpoints, signed requests, order endpoints, real orders, live trading, activation, config write, and runtime publish disabled.

This is a test-contract stabilization patch, not a strategy/sizing activation step.
