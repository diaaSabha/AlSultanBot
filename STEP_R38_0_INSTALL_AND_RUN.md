# Mega Step r38.0 — Install and Run

```powershell
python tools\audit_step_r38_0_pre_private_pre_live_readiness.py
python -m unittest tests.test_pre_private_pre_live_readiness_audit_mega_pack -v
python -u -m data.pre_private_pre_live_readiness_audit_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected approval:

```text
r38_status=PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_MEGA_PACK_COMPLETED
r38_decision=PRE_PRIVATE_PRE_LIVE_READINESS_AUDIT_READY_FOR_READ_ONLY_PRIVATE_ARCHITECTURE_REVIEW_NO_ACTIVATION
version=0.45.7.36-r38.0-r1
source_r37_decision=CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_STABLE_READY_FOR_PRE_PRIVATE_READINESS_AUDIT_NO_LIVE_ACTIVATION
source_r37_passed=True
source_r37_network_used=True
source_r37_public_data_source=BINANCE_PUBLIC_KLINES
evidence_review_fail_count=0
architecture_boundary_fail_count=0
safety_control_fail_count=0
readiness_gate_fail_count=0
architecture_review_only=True
read_only_private_architecture_allowed_next=True
private_runtime_activation_allowed=False
real_credentials_loaded=False
api_key_input_allowed=False
api_key_loaded=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
r38_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_read_only_private_architecture_review_allowed=True
next_private_runtime_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```


## r1 Repair Note

Fixes zero-value validation for `persistence_fail_count=0` and `circuit_breaker_trigger_count=0` so valid zero counts are not treated as missing values.
