# Mega Step r18.1 r1 — Install and Run

```powershell
python tools\audit_step_r18_1_read_only_dashboard.py
python -m unittest tests.test_read_only_live_public_paper_dashboard_control_center -v
python -u -m dashboard.read_only_live_public_paper_dashboard_control_center --overwrite --progress
python -m unittest discover -s tests
```

To launch the dashboard locally:

```powershell
python -u -m dashboard.read_only_live_public_paper_dashboard_control_center --serve --open-browser
```

Then open:

```text
http://127.0.0.1:8181/
```

Expected:

```text
read_only_dashboard_status=READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_CONTROL_CENTER_COMPLETED
read_only_dashboard_decision=READ_ONLY_LIVE_PUBLIC_PAPER_DASHBOARD_READY_FOR_OPERATOR_SAFE_CONTROLS_REVIEW
version=0.45.7.07-r18.1-r1
dashboard_index_created=True
dashboard_api_payload_created=True
safe_enabled_action_count>=6
locked_action_count>=4
unsafe_enabled_action_count=0
api_key_input_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
