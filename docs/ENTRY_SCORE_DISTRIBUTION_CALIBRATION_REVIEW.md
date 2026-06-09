# Step r13.2 — Entry Score Distribution + Composite Score Calibration Review

## Purpose

This step checks whether the entry threshold problem is caused by an unrealistic threshold or by a compressed Composite Score distribution.

It reads r13 lifecycle replay records and analyzes `entry_stack_score`.

## Diagnostics

- mean entry score
- median entry score
- standard deviation
- quantiles p10/p25/p50/p70/p90/p95/p98/p99
- score bucket distribution
- market-state score summaries
- threshold sweep

## Key Questions

- Are most scores clustered between 0.45 and 0.55?
- Is threshold 0.70 statistically too far from the distribution?
- Is the Composite Score compressed by sigmoid/z-score normalization?
- What quantile-based threshold would match the observed score distribution?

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
