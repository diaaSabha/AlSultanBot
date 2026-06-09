$ErrorActionPreference = "Stop"
Write-Host "Installing exact MSE dependencies..."
python -m pip install -r requirements-market-state-engine.txt
Write-Host "Running unit tests..."
python -m unittest discover -s tests
Write-Host "Running exact MSE audit..."
python tools\audit_market_state_engine_exact.py
Write-Host "Running Professional Market State Engine Exact Implementation smoke..."
python -u -m research.market_state_engine_core --input-dir . --output-dir memory\market_state_engine --overwrite --progress --smoke
