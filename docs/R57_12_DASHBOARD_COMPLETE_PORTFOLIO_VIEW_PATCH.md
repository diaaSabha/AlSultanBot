# r57.12 Dashboard Complete Portfolio View Patch

Purpose: replace the minimal r57.12 read-only dashboard view with a complete portfolio monitoring layout.

The dashboard now shows:

- Capital
- Total portfolio open / closed / max positions
- Win rate
- Total session PnL and R
- Open unrealized PnL and R
- Realized closed PnL
- Portfolio edge count and active edge rows
- Open positions table
- Closed positions table
- Edge portfolio overview
- Symbol portfolio overview
- Market source
- Price integrity
- Kill-switch state
- Execution locks

Read-only boundaries:

- No market data fetch by the dashboard
- No payload writer
- No paper order request creation
- No real order request creation
- No live trading
- No runner control

This patch only changes presentation and aggregation logic. It does not modify r57.12 observation runtime.
