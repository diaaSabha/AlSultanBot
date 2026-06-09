# r18.7 — Install and Run

```powershell
python tools\audit_step_r18_7_extended_public_stream_observation.py
python -m unittest tests.test_extended_public_stream_observation_dashboard_live_refresh -v
python -u -m data.extended_public_stream_observation_dashboard_live_refresh --overwrite --progress
python -m unittest discover -s tests
```

Offline deterministic extended observation:

```powershell
python -u -m data.extended_public_stream_observation_dashboard_live_refresh --overwrite --progress --use-fixture-runtime --sleep-seconds 0
```

Optional dashboard:

```powershell
python -u -m data.extended_public_stream_observation_dashboard_live_refresh --serve --open-browser
```

Then open:

```text
http://127.0.0.1:8187/
```

Expected:

```text
extended_public_stream_observation_status=EXTENDED_PUBLIC_STREAM_OBSERVATION_DASHBOARD_LIVE_REFRESH_COMPLETED
extended_public_stream_observation_decision=EXTENDED_PUBLIC_STREAM_OBSERVATION_READY_FOR_PAPER_SIGNAL_RUNTIME_ALIGNMENT_REVIEW
version=0.45.7.13-r18.7
extended_cycle_count>=10
extended_cycle_pass_percent=100.0
extended_market_event_count>=50
extended_health_pass_percent=100.0
dashboard_refresh_snapshot_count>=10
dashboard_refresh_pass_percent=100.0
stale_event_total=0
fallback_reliability_percent=100.0
public_data_only=True
paper_wallet_mark_updates_only=True
dashboard_monitoring_only=True
api_key_required=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
external_submit_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
next_paper_signal_runtime_alignment_review_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
