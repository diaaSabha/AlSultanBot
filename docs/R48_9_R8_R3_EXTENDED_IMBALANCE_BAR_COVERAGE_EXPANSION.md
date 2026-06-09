# r48.9-r8-r3 — Extended Imbalance Bar Coverage Expansion

Version: `0.45.7.48-r48.9-r8-r3`

## Purpose

This step expands the institutional public event tape after r48.9-r8-r2 showed that 25,000 public `aggTrades` per symbol were enough for tick/volume/dollar information bars, but not enough for the three imbalance bar families.

The step changes only the amount of public trade-level data. It does not tune information-bar parameters, imbalance thresholds, entry logic, exit logic, sizing, XGB, symbol filters, or cost/risk geometry.

## Default expansion

- Symbols: 9 core symbols.
- Target: 50,000 public `aggTrades` per symbol.
- Approximate rows: 450,000 trades.
- Endpoint: Binance public `/api/v3/aggTrades` only.
- Output directory: `memory/institutional_event_tape_extended_imbalance_public`.

## Hard exclusions

- No replay validation.
- No runtime parameter publishing.
- No paper start.
- No paper order creation.
- No real order creation.
- No hedge or short order creation.
- No private endpoints.
- No signed requests.
- No account endpoint.
- No fixed timeframe klines.

## Readiness rule

r9-r1 ATR geometry on information bars remains blocked unless all per-symbol / per-bar-type coverage checks pass, including:

- tick bars
- volume bars
- dollar bars
- tick imbalance bars
- volume imbalance bars
- dollar imbalance bars

The minimum remains `120` information bars per symbol/bar-type. This step must not loosen the gate.
