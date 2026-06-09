python toolsaudit_rule_selection_objective_cmab.py
python -m unittest tests.test_rule_selection_objective_cmab_static
python -u -m research.rule_selection_objective_cmab_engine --composite-input-dir memoryinstitutional_composite_score_engine --dynamic-zone-input-dir memorytrue_dynamic_zone_entry_engine --opportunity-input-dir memorymfe_mae_opportunity_scorer --output-dir memoryrule_selection_objective_cmab --overwrite --progress
