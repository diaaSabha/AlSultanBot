# Step r13.16 — Candidate Sample Expansion & Diversification Sensitivity Review

Run:

```powershell
python tools\audit_step_r13_16_candidate_sample_expansion.py
python -m unittest tests.test_candidate_sample_expansion_diversification_sensitivity -v
python -u -m research.candidate_sample_expansion_diversification_sensitivity --target-expanded-record-count 50000 --minimum-expanded-record-count 20000 --minimum-expanded-candidate-count 300 --overwrite --progress
python -m unittest discover -s tests
```

Expected ideal:

```text
candidate_sample_expansion_sensitivity_decision=CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_READY_FOR_DIVERSIFICATION_DECISION_REVIEW
selected_threshold_used=0.7
threshold_changed=False
score_weights_changed=False
expanded_record_count>=20000
expanded_candidate_count>=300
expanded_candidate_state_count>=2
diversification_improved_by_sample_expansion=True
candidate_sample_expansion_sensitivity_passed=True
next_paperbroker_shadow_review_allowed=False
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[]
```
