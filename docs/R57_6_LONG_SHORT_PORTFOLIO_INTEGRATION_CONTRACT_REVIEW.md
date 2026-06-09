# r57.6 — LONG/SHORT Portfolio Integration Contract Review

Version: `0.45.7.57-r57.6`

## Purpose

Freeze the integration contract for the current portfolio shape:

- 2 SHORT edges from the r56 portfolio.
- 1 selected LONG hedge from r57.3/r57.5.

This step is a contract review only. It does not start a runner, does not fetch market data, does not create orders, and does not activate runtime behavior.

## Source

Reads:

```text
memory/auto_edge_discovery_engine_r56/r57_5_long_short_shadow_portfolio_observation_report.json
```

Required source state:

- `r57_5_passed=True`
- `shadow_observation_passed=True`
- `source_short_delta_exposure_detected=True`
- `source_long_counter_edge_required=True`

## Frozen portfolio roles

| Role | Direction | Mechanism |
|---|---:|---|
| Primary short alpha | SHORT | LIQUIDATION_CASCADE |
| Primary short alpha | SHORT | FUNDING_RATE_REVERSION |
| Counter-edge hedge overlay | LONG | MARKET_WIDE_UPSIDE_BREADTH |

## Contract rules

The contract creates:

- Edge integration rules.
- Allocation budget split.
- Exposure caps.
- Conflict handling rules.
- Kill-switch rules.
- Safety review artifacts.

The default risk-budget split is contract-only:

- 40% SHORT Edge #1.
- 40% SHORT Edge #2.
- 20% LONG hedge overlay.

This is not runtime sizing and is not a risk increase. It is a frozen integration contract for a later separate controlled paper start review.

## Outputs

```text
memory/auto_edge_discovery_engine_r56/r57_6_long_short_portfolio_integration_contract_review_report.json
memory/auto_edge_discovery_engine_r56/r57_6_portfolio_integration_contract.json
memory/auto_edge_discovery_engine_r56/r57_6_edge_integration_rules.csv
memory/auto_edge_discovery_engine_r56/r57_6_allocation_contract.csv
memory/auto_edge_discovery_engine_r56/r57_6_exposure_caps.csv
memory/auto_edge_discovery_engine_r56/r57_6_conflict_handling_rules.csv
memory/auto_edge_discovery_engine_r56/r57_6_kill_switch_rules.csv
memory/auto_edge_discovery_engine_r56/r57_6_source_review.csv
memory/auto_edge_discovery_engine_r56/r57_6_safety_review.csv
```

## Safety boundaries

- No API key.
- No private endpoints.
- No signed requests.
- No network calls.
- No order endpoint.
- No paper order request.
- No real order request.
- No live trading.
- No runner start.
- No runtime activation.
- Risk Engine final authority is preserved.
