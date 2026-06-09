# Mega Step r44.0-r1-r2 — Install and Run

```powershell
python tools\audit_step_r43_0_r2_cost_model_calibration.py
python -m unittest tests.test_repaired_micro_shadow_rerun_cost_model_calibration -v
python -m unittest tests.test_legacy_r43_r2_audit_contract_cleanup -v
python -u -m data.legacy_r43_r2_audit_contract_cleanup --overwrite-output --progress
python -u -m data.institutional_dynamic_sizing_engine_completion_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected r44.0-r1-r2 approval:

```text
r44_r1_r2_status=LEGACY_R43_R2_AUDIT_CONTRACT_CLEANUP_COMPLETED
r44_r1_r2_decision=LEGACY_R43_R2_AUDIT_CONTRACT_READY_FOR_FULL_SUITE_RERUN_NO_ACTIVATION
version=0.45.7.42-r44.0-r1-r2
legacy_r43_r2_audit_contract_cleanup_created=True
legacy_r43_r2_cost_assumption_cleaned=True
legacy_r43_r2_pass_assumption_cleaned=True
realistic_cost_can_exceed_fixed_cost_accepted=True
micro_candidate_not_economic_failure_accepted=True
micro_fixed_sizing_not_approved=True
candidate_policy_runtime_activated=False
capital_runtime_change_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
r44_r1_r2_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_full_suite_rerun_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
