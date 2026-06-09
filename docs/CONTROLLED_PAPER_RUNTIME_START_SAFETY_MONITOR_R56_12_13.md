# r56.12-r56.13 — Controlled Paper Runtime Start + Safety Monitor

## Scope

This Mega Step combines:

- r56.12 — Controlled Paper Runtime Start Review / Paper Ledger Only
- r56.13 — Paper Runtime Safety Monitor + Kill Switch

It is still paper-only and review-first. It does not start a runtime loop, does not use credentials, and does not create paper or real order requests.

## Inputs

- `memory/auto_edge_discovery_engine_r56/r56_11_report.json`
- `memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7/r55_7_controlled_paper_observation_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_paper_edge2_observation_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_ttl_enrollment_ledger.csv`
- `memory/auto_edge_discovery_engine_r56/r56_6_portfolio_manifest.json`

## Outputs

- `r56_12_13_report.json`
- `r56_12_13_controlled_paper_runtime_start_contract.json`
- `r56_12_13_safety_monitor_policy.json`
- `r56_12_13_safety_monitor_snapshot.json`
- `r56_12_13_paper_ledger_runtime_contract.json`
- `r56_12_13_dashboard_status.json`
- `r56_12_13_local_input_probe.csv`
- `r56_12_13_next_review_commands.txt`

## Safety Rules

Edge #1:

- Warning at 6 consecutive losses
- Halt at 8 consecutive losses
- Win-rate floor 42% after 20+ signals
- TTL watch below 75%
- TTL warning below 50%
- TTL deprecated below 25%

Edge #2:

- Warning at 4 consecutive losses
- Halt at 5 consecutive losses
- Win-rate floor 44% after 20+ signals
- TTL watch below 75%
- TTL warning below 50%
- TTL deprecated below 40%

## Approval Criteria

The step may be approved only if:

- targeted audit passes,
- targeted unittest passes,
- module run passes with `r56_12_13_passed=True`,
- full unittest suite passes,
- all execution boundaries remain false.

## Boundaries

- No real credentials
- No private endpoints
- No signed requests
- No order endpoints
- No paper order requests
- No real order requests
- No runtime auto-start
- No live trading
