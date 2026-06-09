$ErrorActionPreference = "Stop"
python tools\audit_dynamic_zone_exit_failure_attribution.py
python -m unittest tests\test_dynamic_zone_exit_failure_attribution_static.py
python -u -m research.dynamic_zone_exit_failure_attribution_engine --professional-input-dir memory\professional_exit_rr_review --dynamic-input-dir memory\professional_dynamic_threshold_engine --output-dir memory\dynamic_zone_exit_failure_attribution --overwrite --progress
