# Step r13 — Virtual Trader Full Lifecycle Replay

## Purpose

This step integrates the full review-only trading lifecycle:

- Decision Stack
- Institutional Risk Formula
- Portfolio Guard
- Dynamic Exit Contract
- Exit Arbitration
- Exit Stress Readiness

It remains virtual-trader-only. It does not create orders, paper fills, market close requests, real orders, API keys, private endpoints, or leverage activation.

## Outputs

- `virtual_trader_full_lifecycle_replay_report.json`
- `virtual_trader_full_lifecycle_replay_records.csv`
- `virtual_trader_full_lifecycle_replay_summary.json`

## Required Gates

- entry integration created
- risk formula integration created
- portfolio guard integration created
- exit contract integration created
- exit arbitration integration created
- full lifecycle replay created
- no execution preserved
- risk final authority preserved

## Next Step

If passed:

`Step r14 — PaperBroker Shadow Review / No Actual Paper Execution`
