# Step r11 — Dynamic Risk & Capital Decision Layer Review

Run from project root:

```powershell
python tools\audit_step_r11_dynamic_risk_capital_layer.py
python -m unittest tests.test_smart_growth_dynamic_risk_capital_layer_review -v
python -u -m research.smart_growth_dynamic_risk_capital_layer_review --overwrite --progress
python -m unittest discover -s tests
```

Expected decision:

```text
risk_capital_layer_decision=DYNAMIC_RISK_CAPITAL_LAYER_READY_FOR_STRESS_TEST
```

Governance:

```text
Real Data Only
Virtual Trader Only
No Paper Execution
No Orders
No API Key
No Private Endpoints
No Live Trading
```
