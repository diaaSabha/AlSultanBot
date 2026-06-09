# Step r11.2 — Portfolio Exposure & Correlation Guard Review

## Scope

This step adds an institutional-style portfolio exposure guard above the Dynamic Risk & Capital Layer.

It remains:

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker activation
- No Orders
- No API key
- No Private Endpoints
- No Live Trading
- No Leverage Activation

## Guard Layers

The review evaluates:

- Portfolio heat after each candidate
- Symbol exposure concentration
- Timeframe exposure concentration
- Market-state exposure concentration
- Rule-family exposure concentration
- Correlation proxy score
- Reduce or veto behavior
- Risk final authority preservation

## Outputs

- `portfolio_exposure_correlation_guard_report.json`
- `portfolio_guard_decisions.csv`
- `portfolio_exposure_summary.json`

## Next Step

If passed, the next step is:

`Step r12 — Dynamic Exit Plan Contract + Exit Arbitration Review`
