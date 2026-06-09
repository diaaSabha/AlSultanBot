
# AlSultanBot Mega Step r48.4-r1 — Adaptive Entry Intelligence MTF / Real Walk-Forward Repair

This package replaces r48.4 original with a real time-based walk-forward repair.

## Run from project root

```powershell
python tools/audit_r48_4_adaptive_entry_intelligence_mtf.py
python -m unittest tests.test_adaptive_entry_intelligence_mtf
python -u -m data.adaptive_entry_intelligence_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests
```

## Expected core smoke output

```text
r48_4_status=ADAPTIVE_ENTRY_INTELLIGENCE_MTF_R1_REAL_WALK_FORWARD_COMPLETED
r48_4_decision=ADAPTIVE_ENTRY_INTELLIGENCE_READY_FOR_XGBOOST_PROBABILITY_GATE_REVIEW
version=0.45.7.48-r48.4-r1
real_walk_forward_used=True
wf_time_based_split_used=True
wf_formula_proxy_used=False
wf_window_count=6
wf_windows_passed>=4
next_xgboost_probability_gate_allowed=True
entry_signal_created=False
xgboost_created=False
sizing_created=False
order_created=False
activation_created=False
r48_4_passed=True
blocker_summary=[]
```
