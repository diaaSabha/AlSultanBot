# Mega Step r43.0-r2 — Install and Run

```powershell
python tools\audit_step_r43_0_r2_cost_model_calibration.py
python -m unittest tests.test_repaired_micro_shadow_rerun_cost_model_calibration -v
python -u -m data.repaired_micro_shadow_rerun_cost_model_calibration --overwrite --progress
python -m unittest discover -s tests
```

Expected approval:

```text
r43_r2_status=REPAIRED_MICRO_SHADOW_RERUN_COST_MODEL_CALIBRATION_COMPLETED
r43_r2_decision=REPAIRED_MICRO_SHADOW_RERUN_READY_FOR_MULTI_WINDOW_ROBUSTNESS_REVIEW_NO_ACTIVATION
version=0.45.7.41-r43.0-r2
source_r43_r1_passed=True
source_r42_passed=True
candidate_policy_id=R42-MICRO-SIZING-CANDIDATE-0001
network_used=True
public_data_source=BINANCE_PUBLIC_KLINES
shadow_trade_count>=108
symbol_count>=3
cost_model_row_count=symbol_count
pnl_improvement_usd>0
ev_improvement_usd>0
rerun_gate_fail_count=0
candidate_policy_runtime_activated=False
capital_runtime_change_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
r43_r2_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_multi_window_robustness_review_allowed=True
next_candidate_runtime_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
