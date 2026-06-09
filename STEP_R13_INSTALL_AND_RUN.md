# Step r13 — Virtual Trader Full Lifecycle Replay

Run:

```powershell
python tools\audit_step_r13_virtual_trader_full_lifecycle_replay.py
python -m unittest tests.test_virtual_trader_full_lifecycle_replay -v
python -u -m research.virtual_trader_full_lifecycle_replay --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
virtual_trader_lifecycle_status=VIRTUAL_TRADER_FULL_LIFECYCLE_REPLAY_COMPLETED
virtual_trader_lifecycle_decision=VIRTUAL_TRADER_FULL_LIFECYCLE_REPLAY_READY_FOR_PAPERBROKER_SHADOW_REVIEW
entry_integration_created=True
risk_formula_integration_created=True
portfolio_guard_integration_created=True
exit_contract_integration_created=True
exit_arbitration_integration_created=True
full_lifecycle_replay_created=True
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[]
```

Governance remains locked:

- No Paper Execution
- No PaperBroker activation
- No Orders
- No Market Close
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
