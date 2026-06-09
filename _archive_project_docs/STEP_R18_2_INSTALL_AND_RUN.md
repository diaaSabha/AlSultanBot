# r18.2 — Install and Run

```powershell
python tools\audit_step_r18_2_refresh_based_dashboard_hardening.py
python -m unittest tests.test_refresh_based_dashboard_hardening -v
python -u -m dashboard.refresh_based_dashboard_hardening --overwrite --progress
python -m unittest discover -s tests
```

Run local dashboard:

```powershell
python -u -m dashboard.refresh_based_dashboard_hardening --serve --open-browser
```

Then open:

```text
http://127.0.0.1:8182/
```

Expected:

```text
refresh_dashboard_hardening_status=REFRESH_BASED_DASHBOARD_HARDENING_COMPLETED
refresh_dashboard_hardening_decision=REFRESH_BASED_DASHBOARD_HARDENED_READY_FOR_LIVE_PUBLIC_STREAM_LAYER_REVIEW
version=0.45.7.08-r18.2
refresh_interval_options=5,10,30
default_refresh_seconds=10
stale_warning_seconds=60
safe_enabled_control_count>=8
locked_control_count>=4
unsafe_enabled_control_count=0
manual_refresh_supported=True
auto_refresh_supported=True
pause_resume_supported=True
stale_data_warning_supported=True
websocket_enabled=False
live_stream_enabled=False
api_key_input_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
next_live_public_stream_layer_review_allowed=True
next_websocket_stream_allowed_now=False
blocker_summary=[]
```
