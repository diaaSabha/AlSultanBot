# Mega Step r14.8 r1 — Install and Run

```powershell
python tools\audit_step_r14_8_paper_pilot_continuation.py
python -m unittest tests.test_paper_pilot_continuation_review_controlled_cycle_scaling_readiness -v
python -u -m research.paper_pilot_continuation_review_controlled_cycle_scaling_readiness --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
version=0.45.7.01-r14.8-r1
paper_pilot_continuation_decision=PAPER_PILOT_CONTINUATION_READY_FOR_CONTROLLED_EXTENDED_CYCLE_WINDOW_REVIEW
source_cycle_pass_percent=100.0
continuation_readiness_pass_percent=100.0
critical_gate_fail_count=0
high_gate_fail_count=0
blocker_summary=[]
```
