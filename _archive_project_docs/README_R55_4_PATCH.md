# R55.4 Patch

Mega Step r55.4 — Bybit Derivatives Walk-Forward OOS Validation / No Activation.

Apply from project root using the included PowerShell patch script, then run:

```powershell
python tools/audit_r55_4_bybit_derivatives_walk_forward_oos_validation.py
python -m unittest tests.test_bybit_derivatives_walk_forward_oos_validation_r55_4
python -u -m data.bybit_derivatives_walk_forward_oos_validation_r55_4 --overwrite-output --progress
```
