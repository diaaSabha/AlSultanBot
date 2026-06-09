# Step r13.16-r3 — Large Sample Diversification Sensitivity Rerun

## Purpose

This step reads the already-built 50k sample from r13.16-r2 and performs a focused diversification review.

It does not scan memory randomly. It reads only:

- `memory/expansion_source_discovery_large_sample_builder/large_sample_records.csv`
- `memory/expansion_source_discovery_large_sample_builder/large_sample_builder_report.json`

## Checks

- record count
- candidate count
- state count and concentration
- symbol count and concentration
- timeframe count and concentration

## Decision logic

- If source is invalid or too small: held for source repair.
- If state/symbol/timeframe diversification all pass: candidate quality review allowed.
- If sample is valid but symbol/timeframe concentration is high: diversification repair required.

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
