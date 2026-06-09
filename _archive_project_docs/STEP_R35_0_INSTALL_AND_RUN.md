# Mega Step r35.0 — Install and Run

```powershell
python tools\audit_step_r35_0_24h_observation_stability_governance.py
python -m unittest tests.test_controlled_paper_runtime_24h_observation_continuation_stability_governance -v
python -u -m data.controlled_paper_runtime_24h_observation_continuation_stability_governance --overwrite --progress
python -m unittest discover -s tests
```

Expected approval:

```text
r35_status=CONTROLLED_PAPER_RUNTIME_24H_OBSERVATION_CONTINUATION_STABILITY_GOVERNANCE_COMPLETED
r35_decision=CONTROLLED_PAPER_RUNTIME_24H_OBSERVATION_STABLE_READY_FOR_72H_EXTENSION_NO_LIVE_ACTIVATION
version=0.45.7.33-r35.0
source_r34_decision=CONTROLLED_DEFAULT_PAPER_RUNTIME_COMMIT_READY_FOR_24H_OBSERVATION_CONTINUATION_NO_LIVE_ACTIVATION
source_r34_passed=True
active_paper_policy_id=R32R2R1-CAL-0003
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
closed_trade_count>=160
45<=win_rate_percent<=87
profit_factor>=1.20
net_pnl_usd>0
average_reward_risk_ratio>=1.0
max_consecutive_losses<=4
max_drawdown_percent<=0.35
window_pass_share_percent>=75
symbol_pass_share_percent>=75
circuit_breaker_trigger_count=0
rollback_triggered=False
r35_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_72h_observation_extension_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
