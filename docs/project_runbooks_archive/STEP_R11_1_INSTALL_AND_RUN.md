# Step r11.1 Install and Run

Copy the package files into the project root, then run:

```powershell
python tools\audit_step_r11_1_risk_capital_stress_test.py
python -m unittest tests.test_smart_growth_risk_capital_stress_test_review -v
python -u -m research.smart_growth_risk_capital_stress_test_review --overwrite --progress
python -m unittest discover -s tests
```

Governance remains locked:

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker
- No Orders
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
