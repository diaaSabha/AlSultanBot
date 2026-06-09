# Step r13.15-r2 — Market-State Source Injection Rebuild

Run:

```powershell
python tools\audit_step_r13_15_r2_market_state_source_injection.py
python -m unittest tests.test_market_state_source_injection_rebuild -v
python -u -m research.market_state_source_injection_rebuild --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
market_state_source_injection_rebuild_status=MARKET_STATE_SOURCE_INJECTION_REBUILD_COMPLETED
market_state_source_injection_rebuild_decision=MARKET_STATE_SOURCE_INJECTION_REBUILD_READY_FOR_CANDIDATE_QUALITY_RERUN
full_lifecycle_record_count=5000
record_count_matches_expected=True
component_source_record_count=5000
component_source_coverage_percent=100.0
final_candidate_count=123
unknown_final_candidate_count_after_rebuild=0
unknown_state_share_after_rebuild_percent=0.0
candidate_state_count_after_rebuild>=1
quality_rerun_compatible_output_created=True
market_state_source_injection_rebuild_passed=True
next_candidate_quality_rerun_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```

After success, rerun r13.15 quality review with:

```powershell
python -u -m research.final_candidate_quality_review --r13-14-dir memory\market_state_source_injection_rebuild --output-dir memory\final_candidate_quality_review_rerun_after_state_rebuild --overwrite --progress
```
