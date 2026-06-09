python tools\audit_rso_final_integrity_audit.py
python -m unittest tests.test_rso_final_integrity_audit_static
python -u -m research.rso_final_integrity_audit_engine --rso-input-dir memory\rule_selection_objective_cmab --output-dir memory\rso_final_integrity_audit --overwrite --progress
