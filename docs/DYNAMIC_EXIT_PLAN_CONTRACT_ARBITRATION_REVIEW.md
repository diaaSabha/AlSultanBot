# Step r12 — Dynamic Exit Plan Contract + Exit Arbitration Review / DEPC + EAR

## Purpose

This step creates an internal Dynamic Exit Plan Contract (DEPC) and Exit Arbitration Review (EAR).

It does not execute exits. It creates review-only exit contracts and arbitration verdicts.

## Contract Clauses

### Time-Decay Clause

If the position fails to reach `1R` progress within the first `15` candles, the contract is breached.

### Volatility Clause

If current volatility exceeds `2 sigma` over baseline volatility, the contract enters emergency state.

### Liquidity Clause Proxy

This step does not use a real order book. It uses liquidity proxy fields until a public market-stream step is formally introduced.

## State Machine

- VALID
- BREACHED_TIME_DECAY
- EMERGENCY_VOLATILITY
- BREACHED_LIQUIDITY
- MATURED
- EXPIRED

## Exit Arbitration

EAR uses:

`L_Score = (W1 * conviction_score_proxy) + (W2 * orderflow_imbalance_proxy) - (W3 * time_penalty)`

Verdicts:

- VETO_EXIT
- PROBATION_TRAILING
- EXECUTION_REVIEW

No market close order is created.

## Governance

- Real Data Only
- Virtual Trader Only
- No Paper Execution
- No PaperBroker
- No Orders
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
