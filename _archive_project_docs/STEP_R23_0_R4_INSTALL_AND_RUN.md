# r23.0 r4 — Install and Run

Apply this patch over the current project, then run:

```powershell
python tools\audit_walk_forward_failure_attribution_diagnostics.py
python -m unittest tests.test_walk_forward_failure_attribution_diagnostics -v
python -m unittest tests.test_pre_api_pre_live_safety_architecture_mega_pack -v
python -u -m data.pre_api_pre_live_safety_architecture_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected for the repaired legacy audit:

```text
audit_status=WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_AUDIT_COMPLETED
audit_decision=WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_AUDIT_PASS
overall_status=PASS
venv_scanned=False
site_packages_scanned=False
memory_scanned=False
api_key_required=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
blocker_summary=[]
```
