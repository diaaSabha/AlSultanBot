# AlSultanBot r55.1 Patch

Mega Step: Bybit Expanded Derivatives Dataset Builder / No Activation.

Run from project root after applying the patch:

```powershell
python tools/audit_r55_1_bybit_expanded_derivatives_dataset_builder.py
python -m unittest tests.test_bybit_expanded_derivatives_dataset_builder_r55_1
python -u -m data.bybit_expanded_derivatives_dataset_builder_r55_1 --overwrite-output --progress
```

This step joins existing local r53.0 and r55.0 outputs. It performs no network requests and does not select candidates, run OOS validation, publish runtime parameters, create paper orders, create real orders, or enable live trading.
