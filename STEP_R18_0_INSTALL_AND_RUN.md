# Mega Step r18.0 — Install and Run

```powershell
python tools\audit_step_r18_0_live_public_paper_wallet.py
python -m unittest tests.test_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack -v
python -u -m research.live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

If Binance public network is blocked on your machine, you can test deterministic fixture mode:

```powershell
python -u -m research.live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack --overwrite --progress --use-fixture-market-data
```

Expected live run:

```text
live_public_paper_wallet_status=LIVE_PUBLIC_MARKET_DATA_PAPER_TRADING_VIRTUAL_WALLET_MEGA_PACK_COMPLETED
live_public_paper_wallet_decision=LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW
version=0.45.7.06-r18.0
provider=binance
base_url=https://api.binance.com
public_network_used=True
network_used=True
public_network_requests_limited_to_market_data=True
market_snapshot_count>=3
virtual_wallet_scenario_count=2
virtual_balance_scenarios_usd=1000,10000
paper_trade_count>=2
paper_orders_only=True
no_api_key=True
api_key_required=False
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_request_created=False
real_order_submitted=False
external_submit_allowed=False
live_trading_enabled=False
next_read_only_dashboard_review_allowed=True
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
