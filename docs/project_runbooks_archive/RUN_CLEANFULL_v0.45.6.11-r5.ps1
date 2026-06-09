$ErrorActionPreference = "Stop"
python tools\audit_dynamic_zone_opportunity_scorer.py
python -m unittest tests\test_dynamic_zone_opportunity_scorer_static.py
python -u -m research.dynamic_zone_opportunity_scorer_engine --dynamic-input-dir memory\professional_dynamic_threshold_engine --input-root . --output-dir memory\mfe_mae_opportunity_scorer --overwrite --progress
