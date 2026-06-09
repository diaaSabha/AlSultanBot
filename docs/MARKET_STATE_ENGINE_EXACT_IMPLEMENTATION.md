# CleanFull v0.45.4.3-r2 — Professional Market State Engine Exact Implementation / Virtual Trader Only

This package implements the requested MSE literally:

1. Six target classes: QUIET_BULL, VOLATILE_BULL, QUIET_BEAR, VOLATILE_BEAR, QUIET_RANGE, CHOPPY_RANDOM_WALK.
2. Advanced feature engineering: Hurst Exponent, ATR, GARCH(1,1) volatility forecast using `arch.arch_model`, skewness, kurtosis, trend slope, range compression, volatility expansion.
3. Statistical regime detection: Gaussian Hidden Markov Model using `hmmlearn.hmm.GaussianHMM`, with transition matrix and state probabilities.
4. AI classifier: `xgboost.XGBClassifier`, trained on market state labels using Hurst/GARCH/ATR/skewness/kurtosis/HMM probabilities.
5. Integration layer: candle-by-candle Market State Engine timeline, Permission Matrix, Exit Intelligence directives, Position Sizing directives, and Virtual Trader decisions.

No fallback models are included. No proxy HMM, no simplified GARCH, and no non-XGBoost classifier are accepted.

## Required installation

```powershell
python -m pip install -r requirements-market-state-engine.txt
```

## Run commands

```powershell
cd C:\Users\Razer\Desktop\AlSultanBot
python -m pip install -r requirements-market-state-engine.txt
python -m unittest discover -s tests
python tools\audit_market_state_engine_exact.py
python -u -m research.market_state_engine_core --input-dir . --output-dir memory\market_state_engine --overwrite --progress --smoke
```

## Outputs

- `memory/market_state_engine/market_state_engine_report.json`
- `memory/market_state_engine/market_state_features.csv`
- `memory/market_state_engine/market_state_labels.csv`
- `memory/market_state_engine/hmm_transition_matrix.csv`
- `memory/market_state_engine/hmm_state_probabilities.csv`
- `memory/market_state_engine/xgboost_market_state_predictions.csv`
- `memory/market_state_engine/market_state_timeline.csv`
- `memory/market_state_engine/permission_matrix_decisions.csv`
- `memory/market_state_engine/exit_intelligence_directives.csv`
- `memory/market_state_engine/position_sizing_directives.csv`
- `memory/market_state_engine/virtual_trader_decisions.csv`

## Boundary

Virtual Trader only. No real money execution. No real orders. No live trading activation.
