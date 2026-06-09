# r48.9-r6-r1 — Institutional ATR Engine Hardening

This package replaces the simple ATR prototype with a hardened institutional ATR/NATR component.

## Implemented

- True Range with gap awareness:
  `max(high-low, abs(high-prev_close), abs(low-prev_close))`
- Causal outlier capping before smoothing.
- Capping modes:
  - mean/std
  - median/MAD
  - percentile
  - hybrid conservative cap
- Wilder/RMA ATR.
- EMA ATR comparison.
- NATR cross-symbol scalar.
- Adaptive lookback: high-stress 7, normal 14, calm 21.
- Hysteresis and minimum state duration to prevent volatility-state flip-flop.
- Shock flags:
  - flash-crash/range shock
  - gap shock
  - abnormal TR expansion
- Risk scalar contract:
  - ATR price is the risk-distance scalar.
  - NATR percent is only for cross-symbol/timeframe comparison.
  - Normalized ATR must not be passed into price-risk formulas.

## Safety

No repair, no parameter changes, no runtime publishing, no orders, no paper start.

## Run

```powershell
python -u -m data.institutional_atr_engine_hardening_r48_smoke --overwrite-output --progress
```

## Outputs

- `memory/institutional_atr_engine_hardening/r48_9_r6_r1_institutional_atr_hardening_report.json`
- `memory/institutional_atr_engine_hardening/r48_9_r6_r1_institutional_atr_rows.csv`
- `memory/institutional_atr_engine_hardening/r48_9_r6_r1_symbol_interval_atr_summary.csv`
- `memory/institutional_atr_engine_hardening/r48_9_r6_r1_source_live_public_candles.csv`
