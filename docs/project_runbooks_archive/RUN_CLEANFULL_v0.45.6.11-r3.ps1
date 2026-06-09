$ErrorActionPreference = "Stop"
python tools\audit_robust_entry_rule_redesign.py
python -m unittest tests\test_robust_entry_rule_redesign_static.py
python -u -m research.robust_entry_rule_redesign_engine --professional-input-dir memory\professional_exit_rr_review --dynamic-input-dir memory\professional_dynamic_threshold_engine --output-dir memory\robust_entry_rule_redesign --overwrite --progress
