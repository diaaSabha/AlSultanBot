# Step r12.1 — Exit Contract Stress Test / DEPC + EAR Stress Review

## Purpose

This step stress-tests the Dynamic Exit Plan Contract (DEPC) and Exit Arbitration Review (EAR) from r12.

It does not create market close orders. It only validates that exit contracts and arbitration verdicts behave correctly under pressure.

## Stress Scenarios

- Time-decay failure
- Volatility shock
- Liquidity proxy collapse
- False breach / whipsaw
- Conviction drop
- Orderflow reversal proxy
- Matured TP1

## Expected Verdict Coverage

The review must cover:

- VETO_EXIT
- PROBATION_TRAILING
- EXECUTION_REVIEW
- NO_EXIT_REQUIRED

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker
- No Orders
- No Market Close
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
