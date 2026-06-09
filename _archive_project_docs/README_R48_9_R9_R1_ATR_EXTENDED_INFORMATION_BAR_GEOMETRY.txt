r48.9-r9-r1-hotfix — Institutional ATR + Risk Geometry on Extended Information Bars Contract Alignment Hotfix

Install/copy these files into the project root.

Commands:

python tools\audit_r48_9_r9_r1_institutional_atr_extended_information_bar_geometry.py
python -m unittest tests.test_institutional_atr_extended_information_bar_geometry_r48
python -u -m data.institutional_atr_extended_information_bar_geometry_r48_diagnostic --overwrite-output --progress

Read outputs:

Get-Content memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_atr_extended_information_bar_geometry_report.json
Get-Content memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_atr_extended_information_bar_geometry_summary.csv
Get-Content memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv
Get-Content memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_time_engine_risk_contract_audit.csv

No replay, no runtime publish, no orders, no paper start, no tuning.

Hotfix: aligns r8-r3 source contract and allows duration_ms == 0 as event-time collision diagnostic; duration_ms < 0 remains fatal.
