# Step r13.21 — Install and Run

```powershell
python tools\audit_step_r13_21_rule_outcome_attribution.py
python -m unittest tests.test_rule_outcome_attribution_review -v
python -u -m research.rule_outcome_attribution_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
rule_outcome_attribution_review_status=RULE_OUTCOME_ATTRIBUTION_REVIEW_COMPLETED
rule_outcome_attribution_review_decision=RULE_OUTCOME_ATTRIBUTION_REVIEW_READY_FOR_VIRTUAL_LIFECYCLE_OUTCOME_REVIEW
candidate_count=2000
attribution_group_count>=12
positive_attribution_group_count>=3
diagnostic_edge_only=True
official_pnl_created=False
trading_signal_created=False
paper_order_request_created=False
threshold_changed=False
score_weights_changed=False
rule_outcome_attribution_review_passed=True
next_virtual_lifecycle_outcome_review_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
