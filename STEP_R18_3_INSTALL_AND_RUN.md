# r18.3 — Install and Run

```powershell
python tools\audit_step_r18_3_live_public_websocket_stream_layer.py
python -m unittest tests.test_live_public_websocket_stream_layer -v
python -u -m data.live_public_websocket_stream_layer --overwrite --progress
python -m unittest discover -s tests
```

Offline deterministic fixture run:

```powershell
python -u -m data.live_public_websocket_stream_layer --overwrite --progress --use-fixture-stream --no-rest-fallback
```

Expected:

```text
live_public_stream_layer_status=LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_COMPLETED
live_public_stream_layer_decision=LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW
version=0.45.7.09-r18.3
stream_subscription_count>=10
stream_event_count>=3
stream_health_pass_percent=100.0
stream_check_pass_percent=100.0
paper_wallet_mark_price_update_count>=2
public_stream_only=True
binance_public_stream_only=True
public_market_data_only=True
websocket_design_enabled=True
rest_refresh_fallback_enabled=True
heartbeat_enabled=True
reconnect_policy_created=True
stale_stream_detector_enabled=True
api_key_required=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
external_submit_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
next_dashboard_stream_integration_review_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
