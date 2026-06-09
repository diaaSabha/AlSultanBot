# AlSultanBot r51.2 Patch

Mega Step r51.2 — Direction + r48 Brain Gate Reconstruction Diagnostic / No Activation.

Apply from project root after extracting this patch:

```powershell
.\APPLY_R51_2_PATCH.ps1
```

Then run:

```powershell
python tools/audit_r51_2_direction_brain_gate_reconstruction.py
python -m unittest tests.test_direction_brain_gate_reconstruction_r51_2
python -u -m data.direction_brain_gate_reconstruction_r51_2 --overwrite-output --progress
```

Optional fast diagnostic only:

```powershell
python -u -m data.direction_brain_gate_reconstruction_r51_2 --overwrite-output --progress --max-replay-rows-per-symbol-family 5000
```

No runtime activation, no paper start, no real orders, no API key, no private endpoints.
