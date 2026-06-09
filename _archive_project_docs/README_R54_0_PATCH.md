# AlSultanBot r54.0 Patch

Mega Step r54.0 — Public Derivatives Feature Expansion / 1h Label-First Dataset / No Activation.

Run from project root after applying the patch:

```powershell
python tools/audit_r54_public_derivatives_feature_expansion.py
python -m unittest tests.test_public_derivatives_feature_expansion_r54
python -u -m data.public_derivatives_feature_expansion_r54 --overwrite-output --progress --smoke
python -u -m data.public_derivatives_feature_expansion_r54 --overwrite-output --progress
```

This step reads r53.0 outputs, fetches public Binance futures derivatives data, and creates an augmented feature dataset. No API key, private endpoint, signed request, order endpoint, paper trading, or live trading is used.
