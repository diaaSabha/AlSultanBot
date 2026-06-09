# Mega Step r28.0 — Live Public Multi-Session Paper Rerun with Cost-Aware Exit Candidate

This step validates the frozen r27.0 r2-r1 cost-aware exit candidate against public live market data.

Core design:
- Fetches Binance public klines only through `/api/v3/klines`.
- Runs baseline exit logic and frozen candidate logic in shadow paper mode.
- Compares candidate against baseline across multiple sessions and symbols.
- Candidate remains shadow-only.
- No permanent source commit.
- No default runtime activation.
- No credentials.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No live trading.

If public network fetch fails, deterministic fallback is used so tests can run offline. The runtime report records whether real public network data was used.
