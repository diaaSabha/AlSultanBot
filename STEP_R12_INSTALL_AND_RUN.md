# Step r12 — Dynamic Exit Plan Contract + Exit Arbitration Review / DEPC + EAR

Run:

```powershell
python tools\audit_step_r12_dynamic_exit_plan_contract_arbitration.py
python -m unittest tests.test_dynamic_exit_plan_contract_arbitration_review -v
python -u -m research.dynamic_exit_plan_contract_arbitration_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
dynamic_exit_contract_status=DYNAMIC_EXIT_PLAN_CONTRACT_REVIEW_COMPLETED
dynamic_exit_contract_decision=DYNAMIC_EXIT_CONTRACT_READY_FOR_EXIT_STRESS_TEST
exit_contract_created=True
time_decay_clause_created=True
volatility_clause_created=True
liquidity_clause_proxy_created=True
exit_state_machine_created=True
exit_arbitration_created=True
liquidation_score_created=True
veto_exit_verdict_created=True
probation_trailing_verdict_created=True
execution_review_verdict_created=True
no_market_close_created=True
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
