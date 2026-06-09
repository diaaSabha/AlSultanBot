# r57.12-r1 Read-Only Dashboard

Dedicated dashboard for the old-style lifecycle TTL repair observation.

It reads local r57.12-r1 artifacts only and displays:

- Capital
- Total Portfolio
- Total Session PnL / R
- Open Unrealized PnL / R
- Closed Realized PnL / R
- Closed Win Rate
- Open Positive Share
- Open / Closed Positions
- Portfolio Edges
- TTL and minimum close age
- Continuous refill status
- Edge and symbol breakdown
- Execution locks

Safety boundaries:

- No market fetch by dashboard
- No payload writer
- No order endpoints
- No paper order request creation
- No real orders
- No live trading

Recommended port: 8184 to keep it separate from the older r57.12 dashboard on 8183.
