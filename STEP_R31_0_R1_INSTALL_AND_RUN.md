# Mega Step r31.0 r1 — Install and Run

```powershell
python tools\audit_step_r31_0_r1_win_rate_boundary_acceptance.py
python -m unittest tests.test_win_rate_overfit_boundary_stability_attribution_acceptance_review -v
python -u -m data.win_rate_overfit_boundary_stability_attribution_acceptance_review --overwrite --progress
python -m unittest discover -s tests
```

Offline test only:

```powershell
python -u -m data.win_rate_overfit_boundary_stability_attribution_acceptance_review --overwrite --progress --no-public-network
```

Official approval requires:

```text
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
```

Expected official runtime:

```text
acceptance_review_status=WIN_RATE_OVERFIT_BOUNDARY_STABILITY_ATTRIBUTION_ACCEPTANCE_REVIEW_COMPLETED
acceptance_review_decision=WIN_RATE_OVERFIT_BOUNDARY_ACCEPTED_READY_FOR_LONGER_OBSERVATION_NO_ACTIVATION
version=0.45.7.29-r31.0-r1
source_r31_decision=EXTENDED_LIVE_PUBLIC_PAPER_RUNTIME_SCALING_STABILITY_ROLLBACK_REQUIRED_NO_ACTIVATION
source_r31_win_rate_percent=85.294118
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
profit_factor>=1.20
net_pnl_usd>0
average_reward_risk_ratio>=1.0
45<=win_rate_percent<=87
symbol_concentration_pass_share_percent>=80
window_concentration_pass_share_percent>=75
top_symbol_pnl_share_percent<=35
top_window_pnl_share_percent<=45
rollback_still_required=False
rollback_execution_allowed=False
conditional_tolerance_accepted=True
acceptance_review_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
real_credentials_loaded=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_submitted=False
live_trading_enabled=False
next_longer_live_public_paper_observation_allowed=True
next_real_credential_allowed=False
next_private_endpoint_execution_allowed=False
next_order_endpoint_activation_allowed=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
