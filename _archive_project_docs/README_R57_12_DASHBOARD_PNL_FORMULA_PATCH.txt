r57.12 Dashboard PnL Formula Patch

Purpose:
- Correct Paper PnL display formula.
- Use closed_positions paper_pnl_usd + open_positions paper_unrealized_pnl_usd.
- Keep dashboard read-only.

Commands:
python tools/audit_r57_12_dashboard_pnl_formula_patch.py
python -m unittest tests.test_r57_12_dashboard_pnl_formula_patch
python -u -m dashboard.r57_12_read_only_dashboard --once --progress
python -u -m dashboard.r57_12_read_only_dashboard --serve --port 8183 --auto-open
