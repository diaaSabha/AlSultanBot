# Step r13.15 — Final Candidate Quality Review

Run:

```powershell
python tools\audit_step_r13_15_final_candidate_quality_review.py
python -m unittest tests.test_final_candidate_quality_review -v
python -u -m research.final_candidate_quality_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
final_candidate_quality_review_status=FINAL_CANDIDATE_QUALITY_REVIEW_COMPLETED
final_candidate_quality_review_decision=FINAL_CANDIDATE_QUALITY_REVIEW_READY_FOR_DIVERSIFICATION_OR_SHADOW_REVIEW
full_lifecycle_record_count=5000
record_count_matches_expected=True
final_candidate_count=123
final_candidate_share_percent=2.46
candidate_state_count=1
state_diversification_advisory_warning=True
candidate_quality_review_passed=True
next_diversification_review_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
