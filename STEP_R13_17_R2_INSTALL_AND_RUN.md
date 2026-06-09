# Step r13.17-r2 — Install and Run

```powershell
python tools\audit_step_r13_17_symbol_timeframe_diversification.py
python -m unittest tests.test_symbol_timeframe_diversification_repair -v
python -u -m research.symbol_timeframe_diversification_repair --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
symbol_timeframe_diversification_repair_decision=SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR_READY_FOR_CANDIDATE_QUALITY_REVIEW
cap_enforcement_mode=TARGET_QUOTA_ROTATION_WITH_FEASIBILITY_FILL
source_candidate_count=645
diversified_candidate_count>=250
top_symbol_share_percent<=45
top_timeframe_share_percent<=45
state_diversification_preserved=True
symbol_diversification_repaired=True
timeframe_diversification_repaired=True
threshold_changed=False
score_weights_changed=False
symbol_timeframe_diversification_repair_passed=True
next_candidate_quality_review_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
