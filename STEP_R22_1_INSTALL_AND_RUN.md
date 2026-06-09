# Mega Step r22.1 — Install and Run

```powershell
python tools\audit_step_r22_1_professional_dashboard_ui.py
python -m unittest tests.test_professional_operator_trading_dashboard_ui_rebuild -v
python -u -m data.professional_operator_trading_dashboard_ui_rebuild --overwrite --progress
python -m unittest discover -s tests
```

Open dashboard:

```powershell
start .\memory\professional_operator_trading_dashboard_ui_rebuild\professional_operator_trading_dashboard.html
```

Expected:

```text
professional_dashboard_status=PROFESSIONAL_OPERATOR_TRADING_DASHBOARD_UI_REBUILD_COMPLETED
professional_dashboard_decision=PROFESSIONAL_OPERATOR_TRADING_DASHBOARD_READY_FOR_PRE_API_PRE_LIVE_SAFETY_ARCHITECTURE_REVIEW
version=0.45.7.19-r22.1
professional_ui_section_count>=10
section_visibility_pass_percent=100.0
section_read_only_pass_percent=100.0
safe_enabled_control_count>=5
locked_control_count>=5
unsafe_enabled_control_count=0
professional_dashboard_ui_rebuild_passed=True
api_key_required=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
external_submit_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
live_button_enabled=False
api_key_button_enabled=False
order_button_enabled=False
next_pre_api_pre_live_safety_architecture_mega_pack_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
