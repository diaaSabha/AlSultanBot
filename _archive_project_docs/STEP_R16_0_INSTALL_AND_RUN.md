# Mega Step r16.0 — Install and Run

```powershell
python tools\audit_step_r16_0_multi_session_paper_runtime_hardening.py
python -m unittest tests.test_multi_session_paper_runtime_hardening_mega_pack -v
python -u -m research.multi_session_paper_runtime_hardening_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
multi_session_paper_runtime_status=MULTI_SESSION_PAPER_RUNTIME_HARDENING_MEGA_PACK_COMPLETED
multi_session_paper_runtime_decision=MULTI_SESSION_5_POSITION_PAPER_RUNTIME_HARDENED_READY_FOR_PRE_LIVE_BLOCKER_MATRIX_REVIEW
version=0.45.7.04-r16.0
session_count=4
total_cycle_count=28
paper_position_cap=5
session_pass_percent=100.0
kill_switch_drill_pass_percent=100.0
rollback_drill_pass_percent=100.0
persistence_readback_pass_percent=100.0
paper_only=True
external_submit_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
network_used=False
blocker_summary=[]
```
