python tools\audit_institutional_robust_rule_framework.py
python -m unittest tests.test_institutional_robust_rule_framework_static
python -u -m research.institutional_robust_rule_engine --dynamic-zone-input-dir memory\true_dynamic_zone_entry_engine --opportunity-input-dir memory\mfe_mae_opportunity_scorer --output-dir memory\institutional_robust_rule_framework --overwrite --progress
