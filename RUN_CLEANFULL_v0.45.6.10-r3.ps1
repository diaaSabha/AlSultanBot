python tools\audit_entry_recalibration_forward_revalidation.py
python -m unittest tests\test_entry_recalibration_forward_revalidation_static.py
python -u -m research.entry_recalibration_forward_revalidation_engine --entry-input-dir memory\entry_recalibration_dynamic_zone_review --output-dir memory\entry_recalibration_forward_revalidation --overwrite --progress
