# Mega Step r43.0-r1 — Install and Run

```powershell
python tools\audit_step_r43_0_r1_shadow_repair.py
python -m unittest tests.test_shadow_validation_repair_offline_gate_cost_killswitch_attribution -v
python -u -m data.shadow_validation_repair_offline_gate_cost_killswitch_attribution --overwrite --progress
python -m unittest discover -s tests
```

Optional offline proof:

```powershell
python -u -m data.shadow_validation_repair_offline_gate_cost_killswitch_attribution --overwrite --progress --no-public-network
```

Expected approval:

```text
r43_r1_status=SHADOW_VALIDATION_REPAIR_OFFLINE_GATE_COST_KILLSWITCH_ATTRIBUTION_COMPLETED
r43_r1_decision=SHADOW_VALIDATION_REPAIR_READY_FOR_REPAIRED_MICRO_SHADOW_RERUN_NO_ACTIVATION
version=0.45.7.41-r43.0-r1
source_r43_passed=False
source_r42_passed=True
network_used=True
repair_shadow_trade_count>=72
attribution_symbol_count>=3
repair_gate_fail_count=0
candidate_policy_runtime_activated=False
capital_runtime_change_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
r43_r1_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_repaired_micro_shadow_rerun_allowed=True
next_candidate_runtime_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
