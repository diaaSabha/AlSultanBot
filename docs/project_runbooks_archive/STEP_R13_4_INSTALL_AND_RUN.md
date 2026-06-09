# Step r13.4 — Composite Score Engine Component Attribution + Raw Feature Spread Repair

Run:

```powershell
python tools\audit_step_r13_4_composite_score_component_attribution.py
python -m unittest tests.test_composite_score_component_attribution_repair_review -v
python -u -m research.composite_score_component_attribution_repair_review --overwrite --progress
python -m unittest discover -s tests
```

Expected diagnostic fields:

```text
component_attribution_status=COMPOSITE_SCORE_COMPONENT_ATTRIBUTION_REPAIR_REVIEW_COMPLETED
component_attribution_decision=...
component_score_column_count=...
low_variance_component_count=...
clipping_component_count=...
engine_static_finding_count=...
sigmoid_static_finding_count=...
zscore_static_finding_count=...
clip_static_finding_count=...
weight_static_finding_count=...
component_repair_recommendation_count=...
raw_feature_spread_repair_required=...
clipping_repair_required=...
weight_rebalance_review_required=...
no_execution_preserved=True
risk_final_authority=True
runtime_publish_allowed=False
config_write_allowed=False
blocker_summary=[...]
```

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
