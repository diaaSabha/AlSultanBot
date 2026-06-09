# Mega Step r36.0 — Install and Run

```powershell
python tools\audit_step_r36_0_72h_extension_performance_governance.py
python -m unittest tests.test_controlled_paper_runtime_72h_extension_performance_governance -v
python -u -m data.controlled_paper_runtime_72h_extension_performance_governance --overwrite --progress
python -m unittest discover -s tests
```

Expected approval:

```text
r36_status=CONTROLLED_PAPER_RUNTIME_72H_EXTENSION_PERFORMANCE_GOVERNANCE_COMPLETED
r36_decision=CONTROLLED_PAPER_RUNTIME_72H_STABLE_READY_FOR_7_14_DAY_OBSERVATION_NO_LIVE_ACTIVATION
version=0.45.7.34-r36.0
source_r35_decision=CONTROLLED_PAPER_RUNTIME_24H_OBSERVATION_STABLE_READY_FOR_72H_EXTENSION_NO_LIVE_ACTIVATION
source_r35_passed=True
active_paper_policy_id=R32R2R1-CAL-0003
network_used=True
public_network_requests_executed=True
public_data_source=BINANCE_PUBLIC_KLINES
closed_trade_count>=240
45<=win_rate_percent<=87
profit_factor>=1.20
net_pnl_usd>0
average_reward_risk_ratio>=1.0
max_consecutive_losses<=4
max_drawdown_percent<=0.50
window_pass_share_percent>=75
symbol_pass_share_percent>=75
regime_governance_count>=2
persistence_fail_count=0
circuit_breaker_trigger_count=0
rollback_triggered=False
r36_passed=True
critical_gate_fail_count=0
high_gate_fail_count=0
next_7_14_day_paper_runtime_observation_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
