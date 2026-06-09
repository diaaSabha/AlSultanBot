python -m pip install -r requirements-strategy-state-edge-attribution.txt
python tools\audit_strategy_state_edge_attribution.py
python -m unittest tests\test_strategy_state_edge_attribution_static.py
python -u -m research.strategy_state_edge_attribution_engine --opportunity-input-dir memory\intraday_opportunity_scoring --output-dir memory\strategy_state_edge_attribution --overwrite --progress
