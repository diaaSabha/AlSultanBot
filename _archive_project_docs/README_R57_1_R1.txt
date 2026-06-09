r57.1-r1 — LONG Counter-Edge Feature Expansion Null-Safe Repair

This package repairs the r57.1 crash:
TypeError: unsupported operand type(s) for /: 'NoneType' and 'float'

It overwrites:
- data/autoedge_long_counter_edge_feature_expansion_r57_1.py

It adds:
- tools/audit_r57_1_r1_long_counter_edge_feature_expansion_nullsafe.py
- tests/test_autoedge_long_counter_edge_feature_expansion_r57_1_r1.py
- docs/R57_1_R1_LONG_COUNTER_EDGE_FEATURE_EXPANSION_NULLSAFE.md

Run from project root:
python tools/audit_r57_1_r1_long_counter_edge_feature_expansion_nullsafe.py
python -m unittest tests.test_autoedge_long_counter_edge_feature_expansion_r57_1
python -m unittest tests.test_autoedge_long_counter_edge_feature_expansion_r57_1_r1
python -u -m data.autoedge_long_counter_edge_feature_expansion_r57_1 --overwrite --progress
python -m unittest discover -s tests
