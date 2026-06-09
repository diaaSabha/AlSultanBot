# r50.4 — MID-Volatility Micro-Maker Reversion Evidence Expansion

Purpose: expand evidence for the only promising r50.3 candidate, `MID_VOLATILITY_MICRO_MAKER_REVERSION`, without changing the logic.

Frozen logic:
- Maker-only simulation
- High-volatility hard gate
- MID-volatility isolation
- Fixed micro-horizon = 3 event bars
- Backup horizon 6 is diagnostic-only
- Cancel-if-touched maker guard
- Cost drag gate = 20%
- Minimum pass trade count = 30

Forbidden:
- No grid search
- No threshold tuning
- No runtime parameter publishing
- No orders
- No paper start
- No private endpoints
- No signed requests
- No API keys

Pass only means the candidate is ready for OOS walk-forward review. It does not authorize paper trading.
