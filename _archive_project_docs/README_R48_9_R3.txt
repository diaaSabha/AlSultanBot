AlSultanBot Mega Step r48.9-r3
Live Public Cost-R / Risk Geometry Diagnostic
No Repair / No Parameter Changes / No Tuning / No Orders / No Paper Start

Install:
  Extract this ZIP over the project root with Replace files.

Run:
  Get-ChildItem -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
  python tools/audit_r48_9_r3_live_public_cost_r_risk_geometry_diagnostic.py
  python -m unittest tests.test_live_public_cost_r_risk_geometry_diagnostic
  python -u -m data.live_public_cost_r_risk_geometry_diagnostic_r48_smoke --overwrite-output --progress
  python tools/audit_clean_full_project.py
  python -m unittest discover -s tests

Review first:
  Get-Content memory\live_public_cost_r_risk_geometry_diagnostic\r48_9_r3_cost_r_risk_geometry_report.json
  Get-Content memory\live_public_cost_r_risk_geometry_diagnostic\r48_9_r3_symbol_cost_r_summary.csv
  Get-Content memory\live_public_cost_r_risk_geometry_diagnostic\r48_9_r3_risk_source_summary.csv

This step is diagnostic only. It must not approve paper start.
