r57.12 Dashboard Visual Parity Patch

Purpose:
- Make the r57.12 read-only dashboard visually match the previous r56 professional dashboard style.
- Preserve read-only behavior.

Commands:
python tools/audit_r57_12_dashboard_visual_parity_patch.py
python -m unittest tests.test_r57_12_dashboard_visual_parity_patch
python -u -m dashboard.r57_12_read_only_dashboard --once --progress
python -u -m dashboard.r57_12_read_only_dashboard --serve --port 8183 --auto-open

Safety:
No API key, no private endpoints, no signed requests, no order endpoints, no real orders, no live trading.
