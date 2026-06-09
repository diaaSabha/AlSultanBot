# Mega Step r28.0 — Install and Run

```powershell
python tools\audit_step_r28_0_live_public_multi_session_paper_rerun.py
python -m unittest tests.test_live_public_multi_session_paper_rerun_cost_aware_exit_candidate -v
python -u -m data.live_public_multi_session_paper_rerun_cost_aware_exit_candidate --overwrite --progress
python -m unittest discover -s tests
```

Optional offline/no-network validation:

```powershell
python -u -m data.live_public_multi_session_paper_rerun_cost_aware_exit_candidate --overwrite --progress --no-public-network
```

Expected live-public runtime:

```text
live_public_rerun_status=LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_COST_AWARE_EXIT_CANDIDATE_COMPLETED
live_public_rerun_decision=LIVE_PUBLIC_MULTI_SESSION_PAPER_RERUN_CANDIDATE_READY_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION
version=0.45.7.26-r28.0
candidate_profile_id=BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2
public_network_allowed=True
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
candidate_shadow_only=True
candidate_default_runtime_activation=False
candidate_live_activation_allowed=False
candidate_profit_factor > baseline_profit_factor
candidate_net_pnl_usd > baseline_net_pnl_usd
candidate_net_pnl_usd > 0
candidate_average_reward_risk_ratio >= 1.0
45 <= candidate_win_rate_percent <= 85
live_public_rerun_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
real_credentials_loaded=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
next_source_commit_review_allowed=True
next_real_credential_allowed=False
next_private_endpoint_execution_allowed=False
next_order_endpoint_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
