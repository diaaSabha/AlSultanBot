# AlSultanBot r54.2 Patch

Mega Step: **Public Derivatives Fixed Signal Construction / Train Only / No Activation**

## Install

Extract this patch into the project root.

## Run

```powershell
python tools/audit_r54_2_public_derivatives_fixed_signal_construction.py
python -m unittest tests.test_public_derivatives_fixed_signal_construction_r54_2
python -u -m data.public_derivatives_fixed_signal_construction_r54_2 --overwrite-output --progress
```

## Safety

This step is train-only candidate construction. It does not use holdout for candidate selection, does not run OOS, does not start paper trading, does not publish runtime parameters, and does not create orders.
