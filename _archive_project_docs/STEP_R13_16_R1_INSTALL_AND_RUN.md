# Step r13.16-r1 — Install and Run

```powershell
python tools\audit_step_r13_16_candidate_sample_expansion.py
python -m unittest tests.test_candidate_sample_expansion_diversification_sensitivity -v
python -u -m research.candidate_sample_expansion_diversification_sensitivity --target-expanded-record-count 50000 --minimum-expanded-record-count 20000 --minimum-expanded-candidate-count 300 --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
candidate_sample_expansion_sensitivity_status=CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_COMPLETED
selected_threshold_used=0.7
threshold_changed=False
score_weights_changed=False
expanded_record_count>=20000
expanded_candidate_count>=300
candidate_sample_expansion_sensitivity_passed=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
```
