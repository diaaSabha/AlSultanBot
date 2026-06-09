# r18.5 — Install and Run

```powershell
python tools\audit_step_r18_5_professional_dashboard_ui.py
python -m unittest tests.test_professional_dashboard_ui_ux_stream_display_polish -v
python -u -m dashboard.professional_dashboard_ui_ux_stream_display_polish --overwrite --progress
python -m unittest discover -s tests
```

Run local dashboard:

```powershell
python -u -m dashboard.professional_dashboard_ui_ux_stream_display_polish --serve --open-browser
```

Then open:

```text
http://127.0.0.1:8185/
```

Expected:

```text
professional_dashboard_ui_status=PROFESSIONAL_DASHBOARD_UI_UX_STREAM_DISPLAY_POLISH_COMPLETED
professional_dashboard_ui_decision=PROFESSIONAL_DASHBOARD_UI_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW
version=0.45.7.11-r18.5
professional_dashboard_index_created=True
professional_dashboard_payload_created=True
visible_widget_count>=9
safe_enabled_action_count>=7
locked_action_count>=5
unsafe_enabled_action_count=0
professional_dashboard_ui_polish_passed=True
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
