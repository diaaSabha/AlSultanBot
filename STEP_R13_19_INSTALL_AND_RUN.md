# Step r13.19 — Install and Run

```powershell
python tools\audit_step_r13_19_expanded_candidate_feasibility.py
python -m unittest tests.test_expanded_candidate_feasibility_rerun -v
python -u -m research.expanded_candidate_feasibility_rerun --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
expanded_candidate_feasibility_rerun_status=EXPANDED_CANDIDATE_FEASIBILITY_RERUN_COMPLETED
expanded_candidate_source_count=3000
cap_45_feasible=True
cap_45_feasible_candidate_count>=1000
cap_45_symbol_count>=6
cap_45_timeframe_count>=3
cap_45_state_count>=3
cap_45_top_symbol_share_percent<=45
cap_45_top_timeframe_share_percent<=45
threshold_changed=False
score_weights_changed=False
next_candidate_quality_review_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
