# Step r12.1 — Exit Contract Stress Test / DEPC + EAR Stress Review

Run:

```powershell
python tools\audit_step_r12_1_exit_contract_stress_test.py
python -m unittest tests.test_exit_contract_stress_test_review -v
python -u -m research.exit_contract_stress_test_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
exit_contract_stress_status=EXIT_CONTRACT_STRESS_TEST_COMPLETED
exit_contract_stress_decision=EXIT_CONTRACT_STRESS_TEST_READY_FOR_FULL_LIFECYCLE_REPLAY
time_decay_failure_tested=True
volatility_shock_tested=True
liquidity_collapse_tested=True
false_breach_whipsaw_tested=True
conviction_drop_tested=True
orderflow_reversal_proxy_tested=True
arbitration_consistency_passed=True
verdict_coverage_passed=True
no_market_close_created=True
risk_final_authority=True
blocker_summary=[]
```

Governance remains locked:

- No Paper Execution
- No PaperBroker
- No Orders
- No Market Close
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
