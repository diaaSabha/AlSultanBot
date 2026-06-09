# Step r10.3 — Install and Run

Copy the package contents into the project root, then run:

```powershell
python tools\audit_step_r10_3_decision_stack_walk_forward.py
python -m unittest tests.test_smart_growth_decision_stack_walk_forward_review -v
python -u -m research.smart_growth_decision_stack_walk_forward_review --overwrite --progress
python -m unittest discover -s tests
```

Governance:

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No Orders
- No API Key
- No Private Endpoints
- No Live Trading
