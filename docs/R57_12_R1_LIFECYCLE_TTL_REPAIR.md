# r57.12-r1 — 24H Controlled Paper Portfolio Observation Lifecycle TTL Repair

This repair replaces the incorrect long-position TTL behavior from the first r57.12 package.

## Restored lifecycle semantics

- Experiment duration: 24 hours.
- Paper position TTL: 5 cycles.
- Minimum close age: 2 cycles.
- Continuous refill: enabled, while respecting `max_paper_positions=5`.
- Price source: normalized Binance public `lastPrice` only.

## Safety boundaries

- Public data only.
- No API keys.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order request objects.
- No real orders.
- No live trading.

## Important distinction

`target_observation_hours=24` is the experiment horizon. It is not a position TTL.

`POSITION_TTL_CYCLES=5` is the restored per-position lifecycle TTL.
