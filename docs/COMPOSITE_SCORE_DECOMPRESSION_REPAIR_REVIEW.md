# Step r13.3 — Composite Score Decompression + Raw Signal Distribution Repair

## Purpose

This step reviews the architectural compression inside entry composite scoring.

It does not publish runtime parameters. It does not edit config. It does not execute orders.

## What It Tests

- current compressed entry score distribution
- raw signal proxy distribution
- sigmoid gain repair
- z-score gain repair
- linear spread repair
- quantile threshold review
- regime-adaptive threshold preview

## Core Idea

If the score distribution is too compressed, a threshold such as 0.70 becomes statistically unreachable.

Review-only repair candidates include:

```python
score = sigmoid(raw_score * sigmoid_gain)
score = sigmoid(z_score * zscore_gain)
score = center + (score - center) * linear_gain
```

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
- No runtime publish
- No config write
