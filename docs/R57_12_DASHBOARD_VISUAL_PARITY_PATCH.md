# r57.12 Read-Only Dashboard Visual Parity Patch

This patch replaces the first simple table-style r57.12 dashboard with a read-only dashboard styled like the prior r56 dashboard:

- dark blue professional layout
- metric cards
- recent Net-R curve
- edge breakdown
- symbol breakdown
- execution locks
- latest open/closed positions
- local-only `/api/status`

Safety boundaries remain unchanged:

- no market data fetch from the dashboard
- no payload writer
- no order endpoint
- no real orders
- no live trading
- no runner control
