# Step r10.4 Install and Run

Copy the package files into the project root, then run:

```powershell
python tools\audit_step_r10_4_decision_stack_monte_carlo.py
python -m unittest tests.test_smart_growth_decision_stack_monte_carlo_review -v
python -u -m research.smart_growth_decision_stack_monte_carlo_review --overwrite --progress
python -m unittest discover -s tests
```

Expected decision:

```text
decision_stack_monte_carlo_decision=DECISION_STACK_MONTE_CARLO_REVIEW_READY_FOR_RISK_CAPITAL_LAYER
blocker_summary=[]
```

Governance remains locked: Real Data Only, Virtual Trader Only, No Paper Execution, No Orders, No API Key, No Private Endpoints, No Live Trading.
