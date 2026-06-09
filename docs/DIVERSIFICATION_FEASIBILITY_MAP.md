# Step r13.17-diagnostic — Diversification Feasibility Map

## Purpose

This diagnostic step determines whether the requested symbol/timeframe concentration cap is mathematically feasible from the available source candidates.

It does not repair, execute, publish, or change thresholds.

## Inputs

- `memory/expansion_source_discovery_large_sample_builder/large_sample_candidates.csv`
- optional: `memory/symbol_timeframe_diversification_repair/symbol_timeframe_diversification_repair_report.json`

## Outputs

- `diversification_capacity_by_dimension.csv`
- `diversification_capacity_by_symbol_timeframe_state.csv`
- `diversification_cap_feasibility_scenarios.csv`
- `diversification_feasibility_findings.csv`
- `diversification_feasibility_map_report.json`

## Caps Tested

- 45%
- 50%
- 55%
- 60%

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
