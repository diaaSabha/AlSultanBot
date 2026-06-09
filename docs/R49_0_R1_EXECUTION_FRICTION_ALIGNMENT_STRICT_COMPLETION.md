# r49.0-r1 — Institutional Cost-Drag + OESM Strict Completion

## Scope

This Mega Step replaces the invalid r49.0 foundation draft with a strict review-only implementation.
It does not allow proxy inputs to pass as institutional implementation.

## Required Inputs

The diagnostic requires all of the following artifacts:

1. r9 geometry candidates:
   `memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv`
2. L2/OFI liquidity artifact:
   `memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv`
3. TCA cost model artifact:
   `memory/institutional_tca_review/r49_tca_cost_model.csv`
4. Dynamic sizing input artifact:
   `memory/institutional_dynamic_sizing_review/r49_dynamic_sizing_input.csv`

If any of these artifacts is missing or has an invalid schema, the diagnostic returns:

`EXECUTION_FRICTION_ALIGNMENT_BLOCKED_REQUIRED_SOURCE_ARTIFACTS_NO_PROXY_PASS`

No fallback values are allowed to pass.

## Cost-Drag Engine

The engine calculates total friction as:

`C_total = 2*Fee + E[Slippage] + gamma*sqrt(Q/V) + FundingRate*DeltaT + safety_buffer`

Where:

- `Q` = proposed notional from Dynamic Sizing input.
- `V` = available liquidity from L2/OFI artifact.
- `E[Slippage]` = expected slippage from TCA artifact.
- `FundingRate*DeltaT` = funding/time decay component.

The engine then calculates:

- `rho_cost = C_total / Reward_gross`
- `R_net = (Reward_gross - C_total) / (Risk_gross + C_total)`
- `cost_r = C_total / Risk_gross`

## Pre-Flight Gate

The pre-flight gate returns:

- `GREEN_LIGHT_REVIEW_ONLY`
- `AMBER_LIGHT_REVIEW_ONLY`
- `RED_LIGHT_MARGINAL_EDGE`
- `BLOCKED_REQUIRED_SOURCE_MISSING`

No order is created by any status.

## OESM Contracts

The package includes review-only OESM contracts for:

- full state transition table
- partial fills and cancel-rest decisions
- ghost-order / disconnect reconciliation scenarios
- rate-limit severity ladder and exit priority
- margin/funding health scenarios

These are state-machine review contracts only. They do not call private endpoints and do not create orders.

## Safety Boundaries

- No replay
- No runtime publish
- No paper start
- No real order
- No paper order
- No account endpoint
- No order endpoint
- No signed request
- No API key required
- No dynamic parameter tuning
- RiskEngine remains final authority
