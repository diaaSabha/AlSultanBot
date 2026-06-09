
Mega Step r48.9-r7 — Institutional ATR Risk Geometry Integration Diagnostic
Version: 0.45.7.48-r48.9-r7

Apply this zip at project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run:
python tools\audit_r48_9_r7_institutional_atr_risk_geometry.py
python -m unittest tests.test_institutional_atr_risk_geometry_integration_r48
python -u -m data.institutional_atr_risk_geometry_integration_r48_diagnostic --overwrite-output --progress

Then send:
Get-Content memory\institutional_atr_risk_geometry_integration_diagnostic\r48_9_r7_atr_risk_geometry_report.json
Get-Content memory\institutional_atr_risk_geometry_integration_diagnostic\r48_9_r7_atr_risk_geometry_summary.csv
Get-Content memory\institutional_atr_risk_geometry_integration_diagnostic\r48_9_r7_atr_mode_comparison.csv

This step consumes r48.9-r6-r1 local memory only.
It does not fetch network data.
It does not publish runtime parameters.
It does not create paper or real orders.
It does not start paper trading.
It does not tune parameters or change entry/exit/XGB/sizing/symbol filtering.
