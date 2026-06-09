# r57.12 Dashboard PnL Formula Patch

Corrects the read-only r57.12 dashboard Paper PnL card to use:

`Paper PnL = realized closed pnl + open unrealized pnl`

This patch is display-only/read-only. It does not fetch market data, write payloads, create orders, or enable live trading.
