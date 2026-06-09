# Mega Step r32.0 — Install and Run

```powershell
python tools\audit_step_r32_0_longer_live_public_observation.py
python -m unittest tests.test_longer_live_public_paper_runtime_observation_mega_pack -v
python -u -m data.longer_live_public_paper_runtime_observation_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Offline test only:

```powershell
python -u -m data.longer_live_public_paper_runtime_observation_mega_pack --overwrite --progress --no-public-network
```

Official approval requires:

```text
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
```

Expected official runtime:

```text
long_observation_status=LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_COMPLETED
long_observation_decision=LONGER_LIVE_PUBLIC_PAPER_RUNTIME_OBSERVATION_READY_FOR_MULTI_HOUR_OBSERVATION_NO_ACTIVATION
version=0.45.7.30-r32.0
source_r31_r1_decision=WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION
active_policy_id=BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2
active_policy_scope=PAPER_RUNTIME_DEFAULT_ONLY
symbol_count>=10
ready_session_count>=100
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
closed_trade_count>=80
profit_factor>=1.20
net_pnl_usd>0
average_reward_risk_ratio>=1.0
45<=win_rate_percent<=87
observation_window_pass_share_percent>=75
symbol_observation_pass_share_percent>=75
rollback_triggered=False
long_observation_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
real_credentials_loaded=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
next_multi_hour_live_public_paper_observation_allowed=True
next_real_credential_allowed=False
next_private_endpoint_execution_allowed=False
next_order_endpoint_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
