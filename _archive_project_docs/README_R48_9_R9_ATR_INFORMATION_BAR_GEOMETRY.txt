r48.9-r9 — Institutional ATR + Risk Geometry on Information Bars
No Replay / No Runtime Publish / No Orders / No Paper Start / No Parameter Tuning

INSTALL:
Copy/extract this package into the project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

RUN:
python tools\audit_r48_9_r9_institutional_atr_information_bar_geometry.py
python -m unittest tests.test_institutional_atr_information_bar_geometry_r48
python -u -m data.institutional_atr_information_bar_geometry_r48_diagnostic --overwrite-output --progress

READ OUTPUTS:
Get-Content memory\institutional_atr_geometry_on_information_bars\r48_9_r9_atr_information_bar_geometry_report.json
Get-Content memory\institutional_atr_geometry_on_information_bars\r48_9_r9_atr_information_bar_geometry_summary.csv
Get-Content memory\institutional_atr_geometry_on_information_bars\r48_9_r9_information_bar_geometry_candidates.csv
Get-Content memory\institutional_atr_geometry_on_information_bars\r48_9_r9_time_engine_risk_contract_audit.csv

IMPORTANT:
If your r8-r1 output directory was overwritten by the small sample run, r9 may correctly return REMEDIATION_REQUIRED or insufficient warmup. In that case rerun r8-r1 public aggTrades first, then run r9.
