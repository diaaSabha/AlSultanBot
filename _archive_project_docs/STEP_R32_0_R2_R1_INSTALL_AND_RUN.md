# Mega Step r32.0 r2-r1 — Install and Run

```powershell
python tools\audit_step_r32_0_r2_r1_boundary_calibration.py
python -m unittest tests.test_repair_candidate_boundary_calibration_review -v
python -u -m data.repair_candidate_boundary_calibration_review --overwrite --progress
python -m unittest discover -s tests
```

Official approval requires:

```text
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
shadow_candidate_only=True
calibrated_candidate_activation_allowed=False
default_policy_change_applied=False
runtime_policy_change_applied=False
```

Expected:

```text
boundary_calibration_status=REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_REVIEW_COMPLETED
boundary_calibration_decision=REPAIR_CANDIDATE_BOUNDARY_CALIBRATION_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION
version=0.45.7.30-r32.0-r2-r1
source_r32_r2_decision=REPAIR_CANDIDATE_RERUN_ROLLBACK_REQUIRED_NO_ACTIVATION
source_r32_r2_best_candidate_id=R32R2-CANDIDATE-0002
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
passing_calibration_candidate_count>=1
best_calibration_passed=True
best_win_rate_percent<=87
best_window_pass_share_percent>=75
best_profit_factor>=1.20
best_net_pnl_usd>0
best_average_reward_risk_ratio>=1.0
shadow_candidate_only=True
calibrated_candidate_activation_allowed=False
default_policy_change_applied=False
runtime_policy_change_applied=False
boundary_calibration_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
blocker_summary=[]
```
