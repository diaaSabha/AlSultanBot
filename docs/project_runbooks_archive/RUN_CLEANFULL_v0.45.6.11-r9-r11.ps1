$ErrorActionPreference = "Stop"
python tools\audit_rso_official_review_checkpoint.py
python -m unittest tests.test_rso_official_review_checkpoint_static
python -u -m research.rso_official_review_checkpoint_engine --rso-input-dir memory\rule_selection_objective_cmab --final-audit-input-dir memory\rso_final_integrity_audit --output-dir memory\rso_official_review_checkpoint --overwrite --progress
