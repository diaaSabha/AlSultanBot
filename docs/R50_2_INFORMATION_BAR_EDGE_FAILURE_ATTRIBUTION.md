# r50.2 — Information-Bar Edge Failure Attribution + Directional Signal Diagnostics

## Scope

This Mega Step diagnoses why r50.1 failed after the maker-only information-bar edge redesign. It does not create a new strategy, does not tune thresholds, does not change entry or exit logic, and does not prepare paper trading.

## Inputs

- `memory/information_bar_edge_redesign_r50_1/r50_1_information_bar_edge_redesign_report.json`
- `memory/information_bar_edge_redesign_r50_1/r50_1_candidate_redesign_survival_summary.csv`
- `memory/information_bar_edge_redesign_r50_1/r50_1_redesigned_alpha_replay_trades.csv`
- `memory/information_bar_edge_redesign_r50_1/r50_1_alpha_gate_decisions.csv`
- `memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv`

## Diagnostics Created

1. Candidate-level root cause attribution.
2. Directional long/short signal diagnostics.
3. OFI inversion diagnostics.
4. FracDiff lag diagnostics.
5. Horizon sensitivity diagnostics, explicitly diagnostic-only and not parameter selection.
6. Volatility regime failure breakdown.
7. Maker/adverse-selection post-mortem.
8. Alpha gate block reason breakdown.

## Outputs

- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_information_bar_edge_failure_attribution_report.json`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_console_diagnostic_summary.txt`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_candidate_failure_attribution.csv`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_directional_signal_diagnostics.csv`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_alpha_gate_failure_breakdown.csv`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_horizon_diagnostic.csv`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_regime_breakdown.csv`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_adverse_selection_postmortem.csv`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_source_status.csv`
- `memory/information_bar_edge_failure_attribution_r50_2/r50_2_integrity_audit.csv`

## Safety

Hard locks remain active:

- No network
- No credentials
- No private endpoints
- No signed requests
- No orders
- No order intent
- No paper start
- No live trading
- No runtime publish
- No tuning
- No redesign in this step

## Next Step

If attribution succeeds, the next step is an operator-reviewed redesign iteration such as r50.3. This step alone does not permit paper burn-in.
