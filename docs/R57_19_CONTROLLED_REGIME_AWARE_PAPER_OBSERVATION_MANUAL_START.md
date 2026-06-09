# r57.19 — Controlled Regime-Aware Paper Observation Manual Start / No Real Orders

Purpose: manually start the controlled paper observation from the approved r57.18 start-review contract.

This step creates virtual paper observation positions and review ledgers only. It does not create paper order requests, real order requests, signed requests, private endpoint calls, or live trading.

Core rules:
- r57.18 must be loaded and passed.
- Regime must be valid.
- EXTREME_BULL keeps SHORT budget at zero.
- Accepted positions must stay within the selected confidence-tier LONG budget.
- The start writes open paper observation positions, a paper observation ledger, a regime start snapshot, a safety review, a manual start contract, and a dashboard status file.

Safety boundaries:
- `paper_order_request_created=False`
- `real_order_request_created=False`
- `real_order_submitted=False`
- `private_endpoint_used=False`
- `signed_request_used=False`
- `order_endpoint_used=False`
- `live_trading=False`

Next step: r57.20 — Controlled Regime-Aware Paper Observation Runtime Monitor / No Real Orders.
