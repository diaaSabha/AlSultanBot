python tools\audit_rule_selection_objective_cmab.py
python -m unittest tests.test_rule_selection_objective_cmab_static
python -u -m research.rule_selection_objective_cmab_engine --composite-input-dir memory\institutional_composite_score_engine --dynamic-zone-input-dir memory\true_dynamic_zone_entry_engine --opportunity-input-dir memory\mfe_mae_opportunity_scorer --output-dir memory\rule_selection_objective_cmab --overwrite --progress
