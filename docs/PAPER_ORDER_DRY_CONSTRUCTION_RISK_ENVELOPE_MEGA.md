# Step r13.27-r2 — Paper Order Dry Construction + Risk Envelope Validation + No Submit

## Purpose

Construct local paper order candidate objects from eligible observations and validate them against the frozen risk envelope.

This step creates paper order candidates only. It does not submit paper orders, does not create fills, and does not create real orders.

## Inputs

- `memory/paperbroker_controlled_order_contract_review_mega/paperbroker_controlled_order_contract_review_mega_report.json`
- `memory/paperbroker_controlled_order_contract_review_mega/paper_order_eligible_observation_set.csv`

## Outputs

- `paper_order_dry_candidates.csv`
- `paper_order_dry_candidate_readback.csv`
- `paper_order_risk_envelope_validation.csv`
- `paper_order_dry_construction_gates.csv`
- `paper_order_dry_construction_risk_envelope_mega_report.json`

## Governance

- Real Data Only
- Virtual Trader Only
- Paper Order Candidate Only
- No submit
- No fill
- No real order
- No private endpoints
- No signed requests
- No live trading
- No runtime publish
- No config write


## r1 Repair

Corrected sizing to cap each candidate by the minimum of risk-based sizing, symbol exposure cap, and total exposure divided by max open shadow orders.


## r2 Repair

Applies a tiny notional safety haircut and exposure tolerance to prevent floating-point/rounding drift from breaching frozen exposure caps.
