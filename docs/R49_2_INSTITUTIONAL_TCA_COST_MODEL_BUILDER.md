# r49.2 — Institutional TCA Cost Model Builder

## Scope

This step builds the Transaction Cost Analysis layer required before strict cost-drag execution alignment can pass.

It implements three institutional modules:

1. **Pre-Trade Predictive Cost Engine**
   - Reads r9 information-bar geometry candidates.
   - Reads r49.1 Public L2/OFI liquidity snapshots.
   - Reads the r8-r3 public trade tape to derive a public tape-based ADV estimate.
   - Computes square-root market impact:

   `I_market = Y * sigma_daily * sqrt(Q / V_ADV)`

   where `sigma_daily` is derived from information-bar NATR, `V_ADV` is estimated from public trade tape notional scaled to 24 hours, and `Y` is either an initial review prior or an adaptive post-trade calibration value when available.

2. **Post-Trade Decomposition Engine**
   - If execution fills are available, calculates Implementation Shortfall:

   `IS = (sum(q_i * p_i) - Q * p_decision) / (Q * p_decision) * 10^4`

   - Decomposes IS into:

   `Delay Cost = Q * (p_arrival - p_decision) / (Q * p_decision) * 10^4`

   `Execution Slippage = (sum(q_i * p_i) - Q * p_arrival) / (Q * p_decision) * 10^4`

   - Adds explicit fee attribution separately.

3. **Adaptive Calibration Learning Loop**
   - Compares predicted impact/slippage against realized implicit execution cost.
   - Updates `Y` in local review memory only.
   - Does not publish runtime parameters.

## Strict behavior

This step does not fake post-trade fills. If fills are missing, it can create a pre-trade TCA cost model but it does not approve full TCA readiness.

Expected decision when fills are missing:

`INSTITUTIONAL_TCA_PRE_TRADE_COST_MODEL_READY_POST_TRADE_CALIBRATION_BLOCKED_NO_FILLS`

Expected decision when all required sources and fills are present:

`INSTITUTIONAL_TCA_FULL_COST_MODEL_READY_FOR_R49_STRICT_COST_DRAG_NO_RUNTIME_CHANGE`

## Main artifact

The strict cost-drag layer consumes:

`memory/institutional_tca_review/r49_tca_cost_model.csv`

## Governance

No private endpoints. No signed requests. No account endpoints. No order endpoints. No orders. No paper start. No runtime publish. No proxy pass.
