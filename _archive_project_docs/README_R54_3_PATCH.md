# AlSultanBot r54.3 Patch

Mega Step: Public Derivatives Walk-Forward OOS Validation / No Activation.

Run from project root after applying patch:

```powershell
python tools/audit_r54_3_public_derivatives_walk_forward_oos_validation.py
python -m unittest tests.test_public_derivatives_walk_forward_oos_validation_r54_3
python -u -m data.public_derivatives_walk_forward_oos_validation_r54_3 --overwrite-output --progress
```

This step validates only r54.2 OOS-review-eligible candidates on the reserved r54.1 HOLDOUT split. It does not select, tune, or modify candidate rules.
