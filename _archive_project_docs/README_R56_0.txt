AlSultanBot r56.0 Hotfix Package
AutoEdge Discovery Engine Design Contract + Anti-Overfit Search Space Freeze / No Activation

Fixes included:
1) data module now owns argparse/help and supports --module-level.
2) tools audit has direct-file import path guard for Windows PowerShell.
3) tests expanded for gates, stages, mechanisms, feature uniqueness, combination slot count, and validation failure scenarios.
4) contract/docs now include r55.1 source dependency, r49.2 TCA dependency, and 30-day TTL / alpha-decay review requirement.

Run from project root:
python tools/audit_r56_auto_edge_discovery_engine.py
python -m unittest tests.test_auto_edge_discovery_engine_r56
python -u -m data.auto_edge_discovery_engine_r56 --overwrite-output --progress
python -m unittest discover -s tests
