# AlSultanBot r55.4 — Bybit Derivatives Walk-Forward OOS Validation / No Activation

Validates r55.3 fixed Bybit-derivatives candidates on the reserved HOLDOUT split only.

## Inputs

- `memory/bybit_derivatives_feature_attribution_r55_2/r55_2_bybit_derivatives_directional_samples.csv`
- `memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_bybit_derivatives_fixed_signal_candidates.csv`
- `memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_candidate_rulebook.json`

## Gates

- Minimum OOS candidate samples: 250
- Minimum OOS win rate: 50.5%
- Minimum OOS average net R: > 0
- Minimum OOS profit factor: 1.03
- Minimum OOS symbols: 5
- Maximum top-symbol share: 50%
- Holdout windows: 6
- Minimum passed windows: 4

## Boundaries

No network, no API key, no CoinGlass, no candidate modification, no OOS tuning, no paper start, no runtime publish, no orders, no live trading.

## Commands

```powershell
python tools/audit_r55_4_bybit_derivatives_walk_forward_oos_validation.py
python -m unittest tests.test_bybit_derivatives_walk_forward_oos_validation_r55_4
python -u -m data.bybit_derivatives_walk_forward_oos_validation_r55_4 --overwrite-output --progress
```
