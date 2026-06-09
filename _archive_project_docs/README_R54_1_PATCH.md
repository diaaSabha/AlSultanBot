# AlSultanBot r54.1 Patch

Mega Step r54.1 — Public Derivatives Feature Attribution / Recent Window / No Activation.

Run from project root after applying the patch:

```powershell
python tools/audit_r54_1_public_derivatives_feature_attribution.py
python -m unittest tests.test_public_derivatives_feature_attribution_r54_1
python -u -m data.public_derivatives_feature_attribution_r54_1 --overwrite-output --progress
```

This step reads r54.0A recent-window derivatives-covered features and creates directional label attribution by funding, open interest, long/short ratio, and taker buy ratio conditions. It does not select a strategy, run OOS acceptance, publish parameters, start paper trading, or create orders.
