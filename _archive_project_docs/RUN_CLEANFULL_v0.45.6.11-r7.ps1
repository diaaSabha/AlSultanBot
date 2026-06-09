python tools\audit_institutional_composite_score_engine.py
python -m unittest tests.test_institutional_composite_score_engine_static
python -u -m research.institutional_composite_score_engine --dynamic-zone-input-dir memory\true_dynamic_zone_entry_engine --opportunity-input-dir memory\mfe_mae_opportunity_scorer --output-dir memory\institutional_composite_score_engine --overwrite --progress
