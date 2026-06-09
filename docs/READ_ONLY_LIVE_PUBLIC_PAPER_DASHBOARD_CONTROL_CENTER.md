# Mega Step r18.1 r1 — Read-Only Live Public Paper Dashboard / Control Center UI Build

Repair scope:
- Fix missing `asdict` import.
- Preserve the same r18.1 dashboard scope.

This step builds the actual dashboard UI inside the project.

Allowed working buttons:
- Refresh Now
- Pause Auto Refresh
- Wallet 1000
- Wallet 10000
- Export CSV View
- Open Governance
- Open Alerts

Locked visible buttons:
- LIVE Mode
- Start Live Trading
- Submit Order
- Close Position
- API Key Input

Governance:
- Read-only only
- No API key input
- No external submit
- No real orders
- No live trading
