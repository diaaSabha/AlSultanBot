AlSultanBot r57.12-r1 Full Suite Dashboard Test Isolation Hotfix

Install into project root, then run:

python tools/audit_r57_12_r1_full_suite_dashboard_test_isolation.py
python -m unittest tests.test_r57_12_r1_full_suite_dashboard_test_isolation
python -m unittest tests.test_r57_12_dashboard_visual_parity_patch tests.test_r57_12_dashboard_pnl_formula_patch tests.test_r57_12_dashboard_complete_portfolio_view_patch
python -m unittest discover -s tests

No market fetch. No payload writer. No order endpoints. No real orders. No live trading.
