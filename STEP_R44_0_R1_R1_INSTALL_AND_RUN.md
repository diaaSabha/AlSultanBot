# Mega Step r44.0-r1-r1 — Install and Run

```powershell
python tools\audit_step_r44_0_r1_r1_paper_wallet_nav_legacy_cleanup.py
python -m unittest tests.test_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup -v
python -m unittest tests.test_repaired_micro_shadow_rerun_cost_model_calibration -v
python -u -m data.paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup --overwrite-output --progress
python -u -m data.institutional_dynamic_sizing_engine_completion_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected r44.0-r1-r1 approval:

```text
r44_r1_r1_status=PAPER_WALLET_NAV_SOURCE_LEGACY_R43_R2_TEST_CONTRACT_CLEANUP_COMPLETED
r44_r1_r1_decision=PAPER_WALLET_NAV_SOURCE_AND_LEGACY_TEST_CONTRACT_READY_FOR_R44_R1_RERUN_NO_ACTIVATION
version=0.45.7.42-r44.0-r1-r1
paper_wallet_nav_source_loaded=True
paper_wallet_nav_usd>0
legacy_r43_r2_test_contract_cleanup_created=True
r43_r2_realistic_cost_can_exceed_fixed_cost_accepted=True
r43_r2_failure_on_micro_not_economic_accepted=True
r44_r1_r1_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_r44_r1_rerun_allowed=True
next_candidate_runtime_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```

Expected r44.0-r1 rerun after this repair:

```text
paper_wallet_nav_source_loaded=True
r44_r1_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
blocker_summary=[]
```
