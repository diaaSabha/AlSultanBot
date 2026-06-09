# r55.3A — Bybit Derivatives Signal Feature Rebuild / Train-Only Repair / No Activation

Repairs r55.3 after r55.4 showed positive but too-narrow OOS evidence.

The step reads r55.2 directional samples and optional r55.3/r55.4 read-only diagnostics. It rebuilds broader fixed Bybit derivatives candidates using TRAIN rows only. HOLDOUT is counted as reserved but is never used for candidate metrics, candidate selection, rule modification, or parameter tuning.

Next allowed step on pass: r55.4A repaired OOS validation.

No network, no API key, no CoinGlass, no orders, no paper start, no runtime parameter publish, no live trading.
