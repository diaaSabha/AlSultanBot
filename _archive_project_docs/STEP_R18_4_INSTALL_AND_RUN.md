# r18.4 — Install and Run

```powershell
python tools\audit_step_r18_4_dashboard_stream_integration.py
python -m unittest tests.test_dashboard_stream_integration_health_panel -v
python -u -m dashboard.dashboard_stream_integration_health_panel --overwrite --progress
python -m unittest discover -s tests
```

Run local dashboard:

```powershell
python -u -m dashboard.dashboard_stream_integration_health_panel --serve --open-browser
```

Then open:

```text
http://127.0.0.1:8184/
```

Expected:

```text
dashboard_stream_integration_status=DASHBOARD_STREAM_INTEGRATION_HEALTH_PANEL_COMPLETED
dashboard_stream_integration_decision=DASHBOARD_STREAM_INTEGRATION_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW
version=0.45.7.10-r18.4
dashboard_stream_index_created=True
dashboard_stream_api_payload_created=True
stream_health_panel_rows>=5
stream_cache_display_rows>=3
mark_price_update_rows>=2
displayed_panel_count=6
read_only_panel_count=6
integration_check_pass_percent=100.0
dashboard_stream_integration_passed=True
api_key_required=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
external_submit_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
next_public_stream_runtime_pilot_review_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
