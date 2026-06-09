# AlSultanBot r55.3A Patch

Applies Mega Step r55.3A — Bybit Derivatives Signal Feature Rebuild / Train-Only Repair / No Activation.

Run from project root:

```powershell
python tools/audit_r55_3a_bybit_derivatives_signal_feature_rebuild_train_only_repair.py
python -m unittest tests.test_bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a
python -u -m data.bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a --overwrite-output --progress
```
