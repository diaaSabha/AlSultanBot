# Step r13.16-r2 — Install and Run

```powershell
python tools\audit_step_r13_16_r2_expansion_source_discovery.py
python -m unittest tests.test_expansion_source_discovery_large_sample_builder -v
python -u -m research.expansion_source_discovery_large_sample_builder --target-large-sample-record-count 50000 --minimum-large-sample-record-count 20000 --minimum-candidate-count-after-threshold 300 --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
expansion_source_discovery_large_sample_decision=EXPANSION_SOURCE_DISCOVERY_LARGE_SAMPLE_READY_FOR_DIVERSIFICATION_SENSITIVITY_RERUN
large_sample_record_count>=20000
large_sample_candidate_count>=300
dominant_symbol!=PORTFOLIO
portfolio_summary_sources_excluded=True
threshold_changed=False
score_weights_changed=False
next_diversification_sensitivity_rerun_required=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
