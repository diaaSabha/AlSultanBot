# Step r13.1 — Lifecycle Quality + Cemetery Log + Safe Calibration Review

Run:

```powershell
python tools\audit_step_r13_1_lifecycle_quality_cemetery_calibration.py
python -m unittest tests.test_lifecycle_quality_cemetery_calibration_review -v
python -u -m research.lifecycle_quality_cemetery_calibration_review --overwrite --progress
python -m unittest discover -s tests
```

Expected success fields:

```text
lifecycle_quality_status=LIFECYCLE_QUALITY_CEMETERY_CALIBRATION_REVIEW_COMPLETED
lifecycle_quality_decision=LIFECYCLE_CALIBRATION_READY_FOR_PAPERBROKER_SHADOW_REVIEW
lifecycle_quality_review_created=True
ready_trade_mfe_mae_review_created=True
capital_starvation_test_created=True
cemetery_log_created=True
dropoff_attribution_created=True
safe_calibration_sweep_created=True
no_execution_preserved=True
risk_final_authority=True
blocker_summary=[]
```

Possible held decision:

```text
lifecycle_quality_decision=LIFECYCLE_CALIBRATION_HELD_FOR_OVER_CONSERVATISM_REPAIR
```

This is acceptable if the results show poor ready-trade quality, strong-market starvation, or no safe calibration candidate.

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
