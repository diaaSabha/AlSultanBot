# Mega Step r15.0 — Install and Run

```powershell
python tools\audit_step_r15_0_controlled_5_position_paper_pilot.py
python -m unittest tests.test_controlled_5_position_paper_pilot_mega_pack -v
python -u -m research.controlled_5_position_paper_pilot_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
controlled_5_position_paper_pilot_status=CONTROLLED_5_POSITION_PAPER_PILOT_MEGA_PACK_COMPLETED
controlled_5_position_paper_pilot_decision=CONTROLLED_5_POSITION_PAPER_PILOT_READY_FOR_MULTI_SESSION_RUNTIME_HARDENING_REVIEW
version=0.45.7.03-r15.0
previous_position_cap=3
current_position_cap=5
position_cap_increase_applied=True
cycle_count=14
cycle_pass_percent=100.0
exposure_review_pass_percent=100.0
correlation_review_pass_percent=100.0
paper_only=True
external_submit_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
network_used=False
blocker_summary=[]
```
