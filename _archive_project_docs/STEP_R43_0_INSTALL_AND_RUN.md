# Mega Step r43.0 — Install and Run

```powershell
python tools\audit_step_r43_0_shadow_validation_micro_sizing.py
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate -v
python -u -m data.paper_runtime_shadow_validation_controlled_micro_sizing_candidate --overwrite --progress
python -m unittest discover -s tests
```

Expected approval:

```text
r43_status=PAPER_RUNTIME_SHADOW_VALIDATION_CONTROLLED_MICRO_SIZING_CANDIDATE_COMPLETED
r43_decision=CONTROLLED_MICRO_SIZING_CANDIDATE_SHADOW_VALIDATED_READY_FOR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION
version=0.45.7.41-r43.0
source_r42_passed=True
candidate_policy_id=R42-MICRO-SIZING-CANDIDATE-0001
network_used=True
public_data_source=BINANCE_PUBLIC_KLINES
shadow_trade_count>=72
symbol_shadow_count>=3
shadow_gate_fail_count=0
candidate_policy_runtime_activated=False
capital_runtime_change_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
r43_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_extended_paper_observation_allowed=True
next_candidate_runtime_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
