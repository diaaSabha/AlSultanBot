# Step r13.1 — Lifecycle Quality + Cemetery Log + Safe Calibration Review

## Purpose

This step answers whether a low ready lifecycle share means elite selectivity or capital starvation.

It reads the r13 full lifecycle replay output and creates:

- Quality Test for ready lifecycle trades
- MFE/MAE review
- Capital Starvation Test
- Cemetery Log for rejected lifecycles
- Drop-off attribution
- Safe Calibration Sweep

## Cemetery Log Reasons

- ENTRY_SCORE_BELOW_THRESHOLD
- KELLY_RAW_ZERO_OR_NEGATIVE
- FINAL_RISK_AMOUNT_TOO_SMALL
- ACTIVATION_BAND_WATCH_ONLY
- PORTFOLIO_GUARD_BLOCKED
- CORRELATION_REDUCED_OR_VETO
- EXIT_CONTRACT_BREACHED
- ARBITRATION_EXECUTION_REVIEW
- MISSING_SOURCE_FIELD
- OTHER_REVIEW_REJECTION

## Safe Calibration Sweep

The sweep reviews:

- entry threshold 0.70 and 0.65
- kelly fraction 0.25, 0.30, 0.33

It does not change runtime parameters. It only produces review evidence.

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker activation
- No Orders
- No Market Close
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
