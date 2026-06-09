python -m pip install -r requirements-dynamic-opportunity-thresholds.txt
python tools\audit_dynamic_opportunity_threshold_engine.py
python -m unittest tests\test_dynamic_opportunity_threshold_static.py
python -u -m research.dynamic_opportunity_threshold_engine --opportunity-input-dir memory\intraday_opportunity_scoring --output-dir memory\dynamic_opportunity_thresholds --overwrite --progress
