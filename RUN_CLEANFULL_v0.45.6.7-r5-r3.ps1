python tools\audit_professional_exit_rr_engine.py
python -m unittest tests.test_professional_exit_rr_static
python -u -m research.professional_exit_rr_engine --professional-input-dir memory\professional_dynamic_threshold_engine --input-root . --opportunity-input-dir memory\mfe_mae_opportunity_scorer --output-dir memory\true_dynamic_zone_entry_engine --overwrite --progress
