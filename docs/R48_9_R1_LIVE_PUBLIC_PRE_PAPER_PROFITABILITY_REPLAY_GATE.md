
# r48.9-r1 — Live Public Pre-Paper Profitability Replay Gate

This step replaces the local/historical-only replay gate with a live-public Binance market-data gate.

## Purpose

Before opening any controlled paper pilot start package, this step tests whether the frozen r48 pipeline candidate has positive economics on recent Binance public klines.

## Data source

Public Binance market data only:

- `/api/v3/klines`
- no API key
- no account endpoint
- no order endpoint
- no private endpoint
- no signed request

## It must not do

- no paper start
- no paper order
- no real order
- no live trading
- no XGBoost retraining
- no threshold tuning during replay

## Acceptance gates

- closed replay trades >= 100
- profit factor >= 1.15
- expectancy R > 0.03
- max drawdown <= 8%
- false entry rate <= 40%
- top symbol profit concentration <= 35%
- top regime profit concentration <= 60%
- symbol non-negative rate >= 60%
- fees and slippage included
- no parameter tuning during replay

## Outputs

`memory/live_public_pre_paper_profitability_replay_gate/`:

- `r48_9_r1_live_public_fetch_manifest.csv`
- `r48_9_r1_live_public_candles.csv`
- `r48_9_r1_replay_trades.csv`
- `r48_9_r1_symbol_attribution.csv`
- `r48_9_r1_regime_attribution.csv`
- `r48_9_r1_live_public_replay_report.json`

## Command

```powershell
python tools/audit_r48_9_r1_live_public_pre_paper_profitability_replay_gate.py
python -m unittest tests.test_live_public_pre_paper_profitability_replay_gate
python -u -m data.live_public_pre_paper_profitability_replay_gate_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests
```
