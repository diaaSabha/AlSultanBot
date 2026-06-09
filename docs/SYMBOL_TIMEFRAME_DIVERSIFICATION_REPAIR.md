# Step r13.17-r3 — Symbol-Timeframe Diversification Repair

## Purpose

Repair r13.17-r2. Target quota alone can still fail when the final selected count is lower than the target. Example: 135 candidates in 1h over 267 selected candidates equals 50.56%, even though 135 is 45% of the target 300.

r13.17-r3 applies:

1. Target quota rotation.
2. Post-selection concentration trim.
3. Removal of the weakest candidates from the dominant symbol/timeframe/state until actual final share is below cap.

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No Orders
- No Market Close
- No API key
- No Private endpoints
- No Signed requests
- No Live trading
- No runtime publish
- No config write
