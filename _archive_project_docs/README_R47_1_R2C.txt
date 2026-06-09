Mega Step r47.1-r2c — Production Assert Cleanup + Candidate Scope Repair + True Walk-Forward Optimizer
Version: 0.45.7.47-r47.1-r2c

Run from project root after extracting over the project:

python tools/audit_r47_1_r2_true_walk_forward_optimizer_timeframe_source_repair.py
python -m unittest tests.test_walk_forward_hardening_oos_stability_gate
python -u -m data.walk_forward_hardening_oos_stability_gate --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

Expected governance remains locked. This hotfix does not approve performance; it only repairs project-wide clean audit compatibility and candidate scope.
