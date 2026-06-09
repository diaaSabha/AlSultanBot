# Mega Step r44.1 — Dynamic Sizing Shadow Validation / Trade Eligibility Diagnostics

This step diagnoses why the institutional dynamic sizing engine produced TRADE / SKIP / WATCH decisions.

It does not activate runtime sizing and does not create orders.

Diagnostics include:

- Kelly/Core Risk blocker.
- ATR Stop Distance blocker.
- Volatility-Scaled Position blocker.
- Correlation Penalty blocker.
- Regime Multiplier blocker.
- Liquidity Ceiling blocker.
- Cost Floor / Minimum Viable Position blocker.
- Break-even Return blocker.
- Expected Move vs Required Move blocker.
- Final TRADE / SKIP / WATCH eligibility attribution.

Paper Runtime Only.
Public Live Data Evidence.
No real credentials.
No private endpoints.
No signed requests.
No orders.
No live trading.
