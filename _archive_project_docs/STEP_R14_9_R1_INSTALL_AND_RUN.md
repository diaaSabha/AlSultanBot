# Mega Step r14.9 r1 — Install and Run

```powershell
python tools\audit_step_r14_9_extended_paper_pilot_scaling.py
python -m unittest tests.test_extended_paper_pilot_scaling_mega_pack -v
python -u -m research.extended_paper_pilot_scaling_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected highlights:

```text
extended_paper_pilot_scaling_decision=EXTENDED_PAPER_PILOT_14_CYCLE_OBSERVATION_READY_FOR_5_POSITION_PAPER_PILOT_REVIEW
version=0.45.7.02-r14.9-r1
fourteen_cycle_observation_count=14
fourteen_cycle_pass_percent=100.0
current_position_cap=3
next_position_cap_candidate=5
no_position_expansion_applied=True
paper_position_count_expanded=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
blocker_summary=[]
```
