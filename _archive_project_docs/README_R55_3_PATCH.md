
# R55.3 Patch — Bybit Derivatives Fixed Signal Construction / Train Only / No Activation

## Files

```text
research/bybit_derivatives_fixed_signal_construction_r55_3.py
data/bybit_derivatives_fixed_signal_construction_r55_3.py
tests/test_bybit_derivatives_fixed_signal_construction_r55_3.py
tools/audit_r55_3_bybit_derivatives_fixed_signal_construction.py
docs/BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_R55_3.md
```

## Commands

```powershell
python tools/audit_r55_3_bybit_derivatives_fixed_signal_construction.py
python -m unittest tests.test_bybit_derivatives_fixed_signal_construction_r55_3
python -u -m data.bybit_derivatives_fixed_signal_construction_r55_3 --overwrite-output --progress
```

## Expected next step

```text
R55_4_BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION
```
