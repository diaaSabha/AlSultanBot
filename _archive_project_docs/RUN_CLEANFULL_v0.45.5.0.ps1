$ErrorActionPreference = "Stop"
Write-Host "Running CleanFull v0.45.5.0 Adaptive Strategy Selector Mega-Pack"
python tools\audit_adaptive_strategy_selector.py
python -m unittest tests\test_adaptive_strategy_selector_static.py
python -u -m research.adaptive_strategy_selector_engine --mse-input-dir memory\market_state_engine --output-dir memory\adaptive_strategy_selector --overwrite --progress
