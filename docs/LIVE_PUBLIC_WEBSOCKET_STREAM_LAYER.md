# r18.3 — Live Public WebSocket Stream Layer / Public Data Only

This step creates the public stream layer contract and stream cache for Binance public market data.

Scope:
- Public WebSocket stream contract
- ticker stream subscriptions
- kline_1m stream subscriptions
- heartbeat policy
- reconnect policy
- stale stream detector
- REST refresh fallback
- local stream cache artifacts
- paper wallet mark-price update rows

Boundaries:
- No API key
- No private endpoints
- No signed requests
- No order endpoints
- No external submit
- No real orders
- No live trading

Notes:
The r18.3 runtime uses REST fallback by default for safe local validation and creates the WebSocket stream contract. The actual always-on stream integration belongs in the next dashboard integration step after this layer is approved.
