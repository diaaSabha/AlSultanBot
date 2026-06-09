# AlSultanBot r55.2 Patch

Mega Step: Bybit Derivatives Feature Attribution / No Activation.

Run from project root after applying the patch:

```powershell
python tools/audit_r55_2_bybit_derivatives_feature_attribution.py
python -m unittest tests.test_bybit_derivatives_feature_attribution_r55_2
python -u -m data.bybit_derivatives_feature_attribution_r55_2 --overwrite-output --progress
```

This step uses the local r55.1 dataset only. It performs no public network fetch, no API key use, no CoinGlass use, no candidate construction, no OOS validation, no runtime publish, no paper start, and no order creation.
