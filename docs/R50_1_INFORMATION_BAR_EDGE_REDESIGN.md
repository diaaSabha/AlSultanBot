# r50.1 — Institutional Information-Bar Edge Redesign

## Scope

This Mega Step redesigns the alpha gate after r50.0-r3 proved that the previous five raw information-bar candidates did not survive post-cost cost-drag replay.

This is not runtime, not paper trading, and not order placement.

## Design Requirements Implemented

1. Maker-only simulation, not real maker orders.
2. Larger edge horizon, not just a larger take-profit.
3. Lower trade frequency using deterministic dynamic firing threshold and event-bar cooldown.
4. Expected move must exceed maker friction.
5. Cost-drag pre-filter below 20% before simulated entry.
6. OFI + fractional-differentiation momentum + volatility-regime confirmation.
7. Adverse-selection filter for maker fills.
8. Event-driven replay first.
9. No tuning leak: no grid search, no optimization, no threshold changes.
10. No runtime, no orders, no paper start.

## Default Inputs

- `memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv`
- `memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_information_bars.csv`
- `memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv`
- `memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_adaptive_tca_review.csv`
- `memory/institutional_tca_review/r49_tca_cost_model.csv`
- `memory/information_bar_candidate_replay_validation_r50/r50_information_bar_candidate_replay_report.json`

## Outputs

- `memory/information_bar_edge_redesign_r50_1/r50_1_information_bar_edge_redesign_report.json`
- `memory/information_bar_edge_redesign_r50_1/r50_1_console_surgical_summary.txt`
- `memory/information_bar_edge_redesign_r50_1/r50_1_candidate_redesign_survival_summary.csv`
- `memory/information_bar_edge_redesign_r50_1/r50_1_redesigned_alpha_replay_trades.csv`
- `memory/information_bar_edge_redesign_r50_1/r50_1_alpha_gate_decisions.csv`
- `memory/information_bar_edge_redesign_r50_1/r50_1_source_status.csv`
- `memory/information_bar_edge_redesign_r50_1/r50_1_integrity_audit.csv`
- `memory/information_bar_edge_redesign_r50_1/r50_1_feature_confirmation_audit.csv`

## Pass Logic

A redesigned candidate is `PASSED_ELIGIBLE` only if it survives all review gates:

- Net edge is positive after maker fees, TCA-derived maker slippage, and adverse-selection cost.
- Cost drag is below 20%.
- Trade count is not too low and not excessive after the lower-frequency gate.
- Max drawdown is within the review gate.

Even if r50.1 passes, the next step is OOS / walk-forward review, not paper trading.

## Safety

All safety flags remain locked:

- No network
- No credentials
- No private endpoints
- No signed requests
- No order endpoint
- No order intent
- No real maker order
- No paper order
- No paper start
- No live trading
- No runtime publish
