# Mega Step r27.0 — Install and Run

```powershell
python tools\audit_step_r27_0_cost_aware_exit_rr_repair.py
python -m unittest tests.test_cost_aware_exit_reward_risk_repair_mega_pack -v
python -u -m data.cost_aware_exit_reward_risk_repair_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
cost_aware_exit_rr_repair_status=COST_AWARE_EXIT_REWARD_RISK_REPAIR_MEGA_PACK_COMPLETED
cost_aware_exit_rr_repair_decision=COST_AWARE_EXIT_CANDIDATE_FREEZE_READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RERUN_NO_ACTIVATION
version=0.45.7.25-r27.0-r2-r1
source_r26_profit_factor=0.671112
source_r26_net_pnl_usd=-0.53515001
repair_profile_count>=3
best_profit_factor>=1.20
best_net_pnl_usd>0
best_average_reward_risk_ratio>=0.95
cost_floor_rejection_count>0
profit_factor_improvement>0
net_pnl_improvement_usd>0
cost_aware_exit_rr_repair_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
network_used=False
real_credentials_loaded=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
live_readiness_allowed=False
private_api_readiness_allowed=False
next_multi_session_public_paper_rerun_allowed=True
next_real_credential_allowed=False
next_private_endpoint_execution_allowed=False
next_order_endpoint_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```


## r27.0 r1 Repair Note

This repair fixes:

```text
AttributeError: 'BeforeAfterMetric' object has no attribute 'required_value'
```

Run the same validation commands after applying r1.


## r27.0 r2 Expected Candidate Freeze Fields

```text
candidate_freeze_profile_id=BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2
candidate_freeze_shadow_only=True
candidate_default_runtime_activation=False
candidate_live_activation_allowed=False
best_win_rate_percent between 45 and 85
```


## r27.0 r2-r1 Repair Note

Fixes:

```text
AssertionError: 0 not greater than 0
```

Expected additional field:

```text
limited_cost_floor_rejection_gate_active=True
```
