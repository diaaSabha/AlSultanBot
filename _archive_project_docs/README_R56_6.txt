AlSultanBot r56.6-r1 — Edge Catalog Manager + Economic Mechanism Classification + Monitoring Strictness

This package replaces the earlier r56.6 implementation with a two-edge catalog manager:
- Edge #1 from r55.6 signal policy
- Edge #2 from r56.5 validated AutoEdge catalog

Apply to project root, then run:

python tools/audit_r56_6_edge_catalog_manager.py
python -m unittest tests.test_edge_catalog_manager_r56_6
python -u -m data.edge_catalog_manager_r56_6 --overwrite-output --progress
python -m unittest discover -s tests

Expected report fields:
- edge_1_r55_policy_loaded=True
- edge_2_r56_catalog_loaded=True
- edge_count=2
- standard_monitoring_edge_count=1
- strict_monitoring_edge_count=1
- quarter_kelly_applied=True
- signal_policy_json_count=2
- r56_6_passed=True

No activation is created. Paper activation remains a separate operator-approved future step.
