# Step r13.5 — Entry Stack Component Engine Patch Review / Z-Score + Clipping Repair

## Purpose

This step converts the architectural repair into a review-only patch plan.

It introduces:

```python
z_score = (raw_value - rolling_mean) / (rolling_std + epsilon)
soft_z_score = limit * tanh(z_score / limit)
```

This replaces hard clipping such as:

```python
clipped_z_score = max(min(z_score, 2.5), -2.5)
```

with soft squeezing:

```python
soft_z_score = 3.0 * tanh(z_score / 3.0)
```

## Why

Hard clipping equalizes extreme signals. A z-score of 3 and 5 both become 2.5. Soft squeezing preserves ranking while still controlling extremes.

## Outputs

- hard_clip_findings.csv
- zscore_epsilon_findings.csv
- soft_squeeze_simulation.csv
- entry_stack_engine_patch_plan.csv
- soft_squeeze_formula_review.json
- entry_stack_component_engine_patch_review_report.json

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
- Patch plan is review-only and not applied automatically
