# Step r13.20 — Install and Run

```powershell
python tools\audit_step_r13_20_expanded_candidate_quality.py
python -m unittest tests.test_expanded_candidate_quality_review -v
python -u -m research.expanded_candidate_quality_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
expanded_candidate_quality_review_status=EXPANDED_CANDIDATE_QUALITY_REVIEW_COMPLETED
expanded_candidate_quality_review_decision=EXPANDED_CANDIDATE_QUALITY_REVIEW_READY_FOR_RULE_OUTCOME_ATTRIBUTION_REVIEW
candidate_count=2000
candidate_symbol_count>=6
candidate_timeframe_count>=3
candidate_state_count>=3
top_symbol_share_percent<=45
top_timeframe_share_percent<=45
threshold_pass_candidate_share_percent>=5
threshold_changed=False
score_weights_changed=False
expanded_candidate_quality_review_passed=True
next_rule_outcome_attribution_review_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
