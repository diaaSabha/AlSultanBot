# Mega Step r30.0 — Install and Run

```powershell
python tools\audit_step_r30_0_live_public_post_commit_observation.py
python -m unittest tests.test_live_public_paper_runtime_post_commit_observation_rollback_guard -v
python -u -m data.live_public_paper_runtime_post_commit_observation_rollback_guard --overwrite --progress
python -m unittest discover -s tests
```

Offline/fallback test only:

```powershell
python -u -m data.live_public_paper_runtime_post_commit_observation_rollback_guard --overwrite --progress --no-public-network
```

Official approval requires live public data:

```text
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
```

Expected official runtime:

```text
post_commit_runtime_status=LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_ROLLBACK_GUARD_COMPLETED
post_commit_runtime_decision=LIVE_PUBLIC_PAPER_RUNTIME_POST_COMMIT_OBSERVATION_READY_FOR_EXTENDED_RUNTIME_SCALING_NO_ACTIVATION
version=0.45.7.28-r30.0
source_r29_decision=COST_AWARE_EXIT_CANDIDATE_COMMITTED_FOR_DEFAULT_PAPER_RUNTIME_NO_LIVE_ACTIVATION
active_policy_id=BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2
active_policy_scope=PAPER_RUNTIME_DEFAULT_ONLY
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
default_paper_exit_policy_active=True
profit_factor>=1.20
net_pnl_usd>0
average_reward_risk_ratio>=1.0
45<=win_rate_percent<=85
rollback_guard_created=True
rollback_triggered=False
rollback_execution_allowed=False
post_commit_runtime_observation_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
real_credentials_loaded=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
next_extended_live_public_paper_runtime_scaling_allowed=True
next_real_credential_allowed=False
next_order_endpoint_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
