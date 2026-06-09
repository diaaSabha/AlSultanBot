# Step r11.3 — Institutional Risk Formula Compliance + Activation Calibration Review

Run:

```powershell
python tools\audit_step_r11_3_institutional_risk_formula_compliance.py
python -m unittest tests.test_institutional_risk_formula_compliance_activation_calibration_review -v
python -u -m research.institutional_risk_formula_compliance_activation_calibration_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
institutional_risk_formula_status=INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_REVIEW_COMPLETED
institutional_risk_formula_decision=INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_READY_FOR_EXIT_CONTRACT_REVIEW
formula_compliance_passed=True
activation_calibration_passed=True
kelly_formula_created=True
alpha_multiplier_created=True
volatility_position_size_formula_created=True
drawdown_penalty_formula_created=True
correlation_reduce_veto_rule_created=True
activation_bands_created=True
risk_final_authority=True
blocker_summary=[]
```

Governance remains locked:

- No Paper Execution
- No PaperBroker
- No Orders
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
