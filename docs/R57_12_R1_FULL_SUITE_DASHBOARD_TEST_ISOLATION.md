# r57.12-r1 Full-Suite Dashboard Test Isolation Hotfix

Purpose: isolate stale r57.12 dashboard patch tests after the active observation path moved to r57.12-r1 old-style lifecycle TTL repair.

This package does not change trading logic, position lifecycle, signal pump logic, market data fetching, paper ledger writing, or any order-related behavior.

Safety boundaries:
- No market data fetch from dashboard tests.
- No payload writer.
- No paper order request.
- No real order request.
- No live trading.

Run:

```powershell
python tools/audit_r57_12_r1_full_suite_dashboard_test_isolation.py
python -m unittest tests.test_r57_12_r1_full_suite_dashboard_test_isolation
python -m unittest tests.test_r57_12_dashboard_visual_parity_patch tests.test_r57_12_dashboard_pnl_formula_patch tests.test_r57_12_dashboard_complete_portfolio_view_patch
python -m unittest discover -s tests
```
