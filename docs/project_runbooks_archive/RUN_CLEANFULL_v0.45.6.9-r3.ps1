python tools\audit_entry_recalibration_dynamic_zone.py
python -m unittest tests\test_entry_recalibration_dynamic_zone_static.py
python -u -m research.entry_recalibration_dynamic_zone_engine --professional-input-dir memory\professional_exit_rr_review --dynamic-input-dir memory\professional_dynamic_threshold_engine --output-dir memory\entry_recalibration_dynamic_zone_review --overwrite --progress
