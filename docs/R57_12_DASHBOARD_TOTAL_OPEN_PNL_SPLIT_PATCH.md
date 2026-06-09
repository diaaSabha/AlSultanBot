# r57.12 Dashboard Total/Open PnL Split Patch

Read-only dashboard patch that separates current open portfolio performance from total session performance.

- Open Unrealized PnL = sum(open paper_unrealized_pnl_usd)
- Total Session PnL = realized closed pnl + open unrealized pnl
- Open Unrealized R = sum(open unrealized_r)
- Total Session R = closed realized R + open unrealized R

No market fetch, no payload writer, no order endpoint, no real orders, no live trading.
