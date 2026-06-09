# r18.6 — Install and Run

```powershell
python tools\audit_step_r18_6_public_stream_runtime_pilot.py
python -m unittest tests.test_public_stream_runtime_pilot -v
python -u -m data.public_stream_runtime_pilot --overwrite --progress
python -m unittest discover -s tests
```

Offline deterministic runtime:

```powershell
python -u -m data.public_stream_runtime_pilot --overwrite --progress --use-fixture-runtime --sleep-seconds 0
```

Optional longer local pilot:

```powershell
python -u -m data.public_stream_runtime_pilot --overwrite --progress --cycle-count 10 --sleep-seconds 2
```

Expected:

```text
public_stream_runtime_pilot_status=PUBLIC_STREAM_RUNTIME_PILOT_SHORT_OBSERVATION_COMPLETED
public_stream_runtime_pilot_decision=PUBLIC_STREAM_RUNTIME_PILOT_READY_FOR_EXTENDED_PUBLIC_STREAM_OBSERVATION_REVIEW
version=0.45.7.12-r18.6
runtime_cycle_count>=3
runtime_cycle_pass_percent=100.0
runtime_market_event_count>=15
runtime_health_pass_percent=100.0
runtime_mark_price_update_count>=2
stale_event_total=0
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
next_extended_public_stream_observation_review_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
