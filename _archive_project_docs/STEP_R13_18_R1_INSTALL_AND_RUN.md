# Step r13.18-r1 — Install and Run

```powershell
python tools\audit_step_r13_18_candidate_source_expansion.py
python -m unittest tests.test_candidate_source_expansion_rebuild -v
python -u -m research.candidate_source_expansion_rebuild --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
candidate_source_expansion_rebuild_status=CANDIDATE_SOURCE_EXPANSION_REBUILD_COMPLETED
candidate_source_expansion_rebuild_decision=CANDIDATE_SOURCE_EXPANSION_REBUILD_READY_FOR_FEASIBILITY_RERUN
large_sample_record_count=50000
expanded_candidate_count=3000
candidate_symbol_count>=6
candidate_timeframe_count>=3
candidate_state_count>=3
top_symbol_share_percent<=35
top_timeframe_share_percent<=50
top_state_share_percent<=70
threshold_changed=False
score_weights_changed=False
candidate_source_expansion_rebuild_passed=True
next_feasibility_rerun_required=True
next_candidate_quality_review_allowed=False
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
