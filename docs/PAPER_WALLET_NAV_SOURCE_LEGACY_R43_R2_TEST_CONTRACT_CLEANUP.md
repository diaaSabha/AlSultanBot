# Mega Step r44.0-r1-r1 — Paper Wallet NAV Source + Legacy r43.0-r2 Test Contract Cleanup

This repair does two things only:

1. Creates or repairs the official Paper Wallet NAV source:
   `memory/paper_wallet/paper_wallet_state.json`

2. Cleans up the legacy r43.0-r2 unit-test contract:
   - It no longer assumes calibrated cost must be less than old fixed cost.
   - It accepts that r43.0-r2 may correctly fail when MICRO sizing is not economic.
   - It keeps all no-activation, no-order, no-live governance assertions.

No real credentials.
No private endpoints.
No signed requests.
No orders.
No live trading.
