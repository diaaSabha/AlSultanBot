
# r53.1 Patch — Label-First Feature Attribution / No Activation

Install by copying the patch contents into the project root.

Run:

```powershell
python tools/audit_r53_1_label_first_feature_attribution.py
python -m unittest tests.test_label_first_feature_attribution_r53_1
python -u -m data.label_first_feature_attribution_r53_1 --overwrite-output --progress
```

This step requires r53.0 full output in:

```text
memory/label_first_signal_quality_rebuild_r53_0/
```

It does not call Binance, does not use information bars, does not select a strategy, and does not start paper trading.
