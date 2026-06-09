# Mega Step r31.0 r1 — Win-Rate Overfit Boundary + Stability Attribution Acceptance Review

This Mega Step reviews r31.0's high rollback trigger caused by a marginal win-rate boundary breach.

It does not blindly relax the gate. It accepts the 85–87% win-rate tolerance band only if:
- Live public data is confirmed.
- PF remains strong.
- Net PnL remains positive.
- Average reward/risk remains >= 1.0.
- Symbol concentration is acceptable.
- Window concentration is acceptable.
- No critical rollback remains.
- No orders/live/private/API paths are opened.

Offline/deterministic fallback is only for tests and cannot approve this step.
