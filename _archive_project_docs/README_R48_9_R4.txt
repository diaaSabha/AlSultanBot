Mega Step r48.9-r4
Institutional Volatility & Cost-R Risk Model Diagnostic
No Repair / No Parameter Changes / No Tuning / No Orders / No Paper Start

Run only the diagnostic result command:

python -u -m data.institutional_volatility_cost_r_risk_model_diagnostic_r48_smoke --overwrite-output --progress

Optional code audit:
python tools/audit_r48_9_r4_institutional_volatility_cost_r_risk_model_diagnostic.py

Read results:
Get-Content memory\institutional_volatility_cost_r_risk_model_diagnostic\r48_9_r4_institutional_volatility_cost_r_report.json
Get-Content memory\institutional_volatility_cost_r_risk_model_diagnostic\r48_9_r4_model_summary.csv
Get-Content memory\institutional_volatility_cost_r_risk_model_diagnostic\r48_9_r4_institutional_model_ranking.csv
