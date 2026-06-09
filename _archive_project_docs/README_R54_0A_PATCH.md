# AlSultanBot r54.0A Patch

Mega Step r54.0A — Public Derivatives History Coverage Remediation / Recent Window / No Activation.

Run from project root after applying the patch:

```powershell
python tools/audit_r54_0a_public_derivatives_history_coverage_remediation.py
python -m unittest tests.test_public_derivatives_history_coverage_remediation_r54_0a
python -u -m data.public_derivatives_history_coverage_remediation_r54_0a --overwrite-output --progress --smoke
python -u -m data.public_derivatives_history_coverage_remediation_r54_0a --overwrite-output --progress --recent-rows-per-symbol 720
```

This step reads r53.0 outputs and remediates r54.0 derivative coverage by building a recent derivatives-covered feature dataset. It uses public Binance futures endpoints only. No API key, private endpoint, signed request, order endpoint, paper trading, or live trading is used.
