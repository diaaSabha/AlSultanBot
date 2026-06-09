# r57.3-r1 — LONG Counter-Edge Catalog Review Import Contract Hotfix

Purpose: repair the r57.3 targeted test import typo that referenced `SOURCE_SOURCE_*` constants instead of the official `SOURCE_*` constants.

Scope:
- Test import contract repair only.
- Adds backward-compatible aliases in the r57.3 module.
- No strategy changes.
- No search tuning.
- No runtime activation.
- No data fetch.
- No orders.

Expected next command sequence:
1. `python tools/audit_r57_3_r1_catalog_review_import_contract_hotfix.py`
2. `python -m unittest tests.test_autoedge_long_counter_edge_catalog_review_r57_3`
3. `python -u -m data.autoedge_long_counter_edge_catalog_review_r57_3 --overwrite --progress`
4. `python -m unittest discover -s tests`
