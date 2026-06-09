$ErrorActionPreference = "Stop"
python tools\audit_opportunity_filter_validation.py
python -m unittest tests\test_opportunity_filter_validation_static.py
python -u -m research.opportunity_filter_validation_engine --opportunity-input-dir memory\intraday_opportunity_scoring --output-dir memory\opportunity_filter_validation --overwrite --progress
