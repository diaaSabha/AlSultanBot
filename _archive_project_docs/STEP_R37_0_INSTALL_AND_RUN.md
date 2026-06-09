# Mega Step r37.0 — Install and Run

```powershell
python tools\audit_step_r37_0_7_14_day_observation_mega_pack.py
python -m unittest tests.test_controlled_paper_runtime_7_14_day_observation_mega_pack -v
python -u -m data.controlled_paper_runtime_7_14_day_observation_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected approval:

```text
r37_status=CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_MEGA_PACK_COMPLETED
r37_decision=CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_STABLE_READY_FOR_PRE_PRIVATE_READINESS_AUDIT_NO_LIVE_ACTIVATION
version=0.45.7.35-r37.0
source_r36_decision=CONTROLLED_PAPER_RUNTIME_72H_STABLE_READY_FOR_7_14_DAY_OBSERVATION_NO_LIVE_ACTIVATION
source_r36_passed=True
active_paper_policy_id=R32R2R1-CAL-0003
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
day_count>=7
closed_trade_count>=480
45<=win_rate_percent<=87
profit_factor>=1.20
net_pnl_usd>0
average_reward_risk_ratio>=1.0
max_consecutive_losses<=4
max_drawdown_percent<=0.70
daily_pass_share_percent>=75
window_pass_share_percent>=75
symbol_pass_share_percent>=75
regime_pass_share_percent>=50
top_regime_pnl_share_percent<=70
rolling_window_pass_share_percent>=75
persistence_fail_count=0
circuit_breaker_trigger_count=0
rollback_triggered=False
r37_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_pre_private_readiness_audit_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
