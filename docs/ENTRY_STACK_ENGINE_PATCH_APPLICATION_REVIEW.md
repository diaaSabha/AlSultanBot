# Step r13.6 — Entry Stack Engine Patch Application Review

## Purpose

This step applies the epsilon-protected z-score and soft-squeeze repair in review-only mode.

It does not edit runtime code, does not publish configuration, and does not enable PaperBroker.

## What It Creates

- `patched_entry_stack_score_records.csv`
- `entry_stack_distribution_comparison.csv`
- `regime_adaptive_threshold_preview.csv`
- `entry_stack_engine_patch_application_review_report.json`

## Formula

```python
z_score = (raw_value - rolling_mean) / (rolling_std + epsilon)
soft_z_score = limit * tanh(z_score / limit)
```

For component-level repair, repaired components are transformed and blended with original score for review-only comparison.

## Success Criteria

- repaired score std improves
- p90/p95 tail improves
- above 0.70 share moves into a target review band
- no execution flags remain locked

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
