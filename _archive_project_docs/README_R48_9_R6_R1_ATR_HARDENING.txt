Mega Step r48.9-r6-r1 — Institutional ATR Engine Hardening
Version: 0.45.7.48-r48.9-r6-r1

This package implements the institutional ATR engine directly:
- True Range with gaps
- Causal Winsorization/outlier capping before smoothing
- Mean/std, median/MAD, percentile, hybrid cap modes
- Wilder/RMA smoothing
- EMA comparison
- NATR cross-symbol normalization
- Adaptive lookback with hysteresis and minimum state duration
- Shock detection
- Risk scalar contract audit

Run:
python -u -m data.institutional_atr_engine_hardening_r48_smoke --overwrite-output --progress

Then send:
Get-Content memory\institutional_atr_engine_hardening\r48_9_r6_r1_institutional_atr_hardening_report.json
Get-Content memory\institutional_atr_engine_hardening\r48_9_r6_r1_symbol_interval_atr_summary.csv

No repair, no tuning, no orders, no paper start.
