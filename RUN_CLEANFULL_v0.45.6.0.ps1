$ErrorActionPreference = "Stop"
python tools\audit_intraday_opportunity_scoring.py
python -m unittest tests\test_intraday_opportunity_scoring_static.py
python -u -m research.intraday_opportunity_scoring_engine --selector-input-dir memory\adaptive_strategy_selector --mse-input-dir memory\market_state_engine --output-dir memory\intraday_opportunity_scoring --overwrite --progress
