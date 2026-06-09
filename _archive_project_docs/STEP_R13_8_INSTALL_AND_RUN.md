# Step r13.8-r1 — Expanded Telemetry Component Calibration Rerun / Selection Repair

Run:

```powershell
python tools\audit_step_r13_8_expanded_telemetry_calibration.py
python -m unittest tests.test_expanded_telemetry_component_calibration_rerun -v
python -u -m research.expanded_telemetry_component_calibration_rerun --overwrite --progress
python -m unittest discover -s tests
```

Important interpretation:

```text
selected_expanded_calibration_created=True
selected_calibration_full_pass=True/False
selected_calibration_partial_only=True/False
selected_calibration_tier=FULL_RULE / SAFE_PARTIAL_DIAGNOSTIC / FALLBACK_DIAGNOSTIC_NOT_FULL_PASS
```

If `selected_calibration_full_pass=False`, the step is diagnostic only and should remain held.
