# Step r10.1 — Legacy Test Suite Stabilization / Pre-Existing Audit + Exit RR Repair

Purpose: stabilize the pre-existing test suite after Step r10 without changing the Smart Growth Orchestrator logic.

This step only addresses two pre-existing/full-suite blockers observed after Step r10:

1. Legacy audit tools raising `UnicodeDecodeError` while reading project files as UTF-8.
2. `tests.test_exit_rr_pnl_integrity_repair_static` failing because the Exit RR repair engine does not prefer explicit test fixture input before project memory.

Governance:
- No trading runtime activation.
- No paperbroker activation.
- No API key.
- No private endpoints.
- No signed requests.
- No order endpoint.
- No real orders.
- No live trading.
- No network use.

Run:

```powershell
python tools\apply_step_r10_1_legacy_test_suite_stabilization.py
python tools\audit_step_r10_1_legacy_test_suite_stabilization.py
python -m unittest tests.test_exit_rr_pnl_integrity_repair_static
python -m unittest discover -s tests
```

Approval condition:

```text
python -m unittest discover -s tests
OK
```
