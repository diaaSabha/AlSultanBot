# r57.1-r1 — LONG Counter-Edge Feature Expansion Null-Safe Repair

Purpose: repair r57.1 feature expansion crash caused by dividing a missing liquidation feature value (`None`) by a numeric scale.

Scope:
- Keeps r57.1 module path unchanged so existing tests and runtime commands continue to work.
- Updates version to `0.45.7.57-r57.1-r1`.
- Replaces unsafe liquidation division with `scale_value(liquidation_v, liquidation_scale)`.
- Preserves LONG-only research mode.
- Preserves long_net_r label-only behavior.
- No orders, no live trading, no runtime activation, no network requirement.

Expected command flow:

```powershell
python tools/audit_r57_1_r1_long_counter_edge_feature_expansion_nullsafe.py
python -m unittest tests.test_autoedge_long_counter_edge_feature_expansion_r57_1
python -m unittest tests.test_autoedge_long_counter_edge_feature_expansion_r57_1_r1
python -u -m data.autoedge_long_counter_edge_feature_expansion_r57_1 --overwrite --progress
python -m unittest discover -s tests
```
