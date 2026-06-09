# Step r13.17-diagnostic — Install and Run

```powershell
python tools\audit_step_r13_17_diagnostic_diversification_feasibility.py
python -m unittest tests.test_diversification_feasibility_map -v
python -u -m research.diversification_feasibility_map --overwrite --progress
python -m unittest discover -s tests
```

Expected key outputs:

```text
diversification_feasibility_map_status=DIVERSIFICATION_FEASIBILITY_MAP_COMPLETED
source_candidate_count=645
cap_45_feasible=<True/False>
cap_45_feasible_candidate_count=<number>
lowest_feasible_cap_percent=<45/50/55/60/0>
next_policy_repair_allowed=<True/False>
next_cap_policy_review_required=<True/False>
next_candidate_source_expansion_required=<True/False>
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
