# Step r13.3 — Composite Score Decompression + Raw Signal Distribution Repair

Run:

```powershell
python tools\audit_step_r13_3_composite_score_decompression.py
python -m unittest tests.test_composite_score_decompression_repair_review -v
python -u -m research.composite_score_decompression_repair_review --overwrite --progress
python -m unittest discover -s tests
```

Expected diagnostic fields:

```text
composite_score_decompression_status=COMPOSITE_SCORE_DECOMPRESSION_REPAIR_REVIEW_COMPLETED
source_current_mean_score=...
source_current_std_score=...
source_current_p90_score=...
source_current_p95_score=...
source_current_above_070_share_percent=...
sigmoid_gain_sweep_created=True
zscore_gain_sweep_created=True
linear_spread_sweep_created=True
composite_score_decompression_candidate_created=...
recommended_method=...
recommended_gain=...
recommended_entry_threshold=...
runtime_publish_allowed=False
config_write_allowed=False
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[...]
```

If ready, next step is a rerun package that applies the selected review-only score repair to the lifecycle replay and repeats r13/r13.1 checks.

Governance remains locked:

- No Paper Execution
- No PaperBroker activation
- No Orders
- No Market Close
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
- No runtime publish
- No config write
