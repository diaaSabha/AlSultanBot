# Step r13.18-r1 — Candidate Source Expansion / Diversity Gate Repair

## Purpose

Repair Step r13.18 gate logic.

The original r13.18 correctly expanded the real run to:

- 3000 candidates
- 8 symbols
- 3 timeframes
- 3 states
- top symbol near 20%
- top timeframe near 40%

However, it used a hard per-bucket minimum gate that can fail even when diversification is clearly improved.

r13.18-r1 replaces hard per-bucket minimums with:

- symbol count gate
- timeframe count gate
- state count gate
- top symbol concentration gate
- top timeframe concentration gate
- top state concentration gate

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
