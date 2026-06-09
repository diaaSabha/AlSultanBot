# r23.0 r4 — Legacy Walk-Forward Failure Attribution Audit Stabilization Repair

This repair does not change r23.0 runtime logic.

It fixes a legacy audit failure where the walk-forward failure attribution audit was scanning `.venv/Lib/site-packages`, producing a huge audit surface unrelated to the project.

The repaired audit:
- Scans only project source folders.
- Excludes `.venv`, `site-packages`, `memory`, `__pycache__`, build folders, and git caches.
- Keeps no-order/no-live governance checks.
- Returns the same `run_audit()` shape expected by the existing unit test.

Safety boundaries remain:
- No API key.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No real orders.
- No live trading.
