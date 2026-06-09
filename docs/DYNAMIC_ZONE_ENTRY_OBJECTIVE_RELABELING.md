# CleanFull v0.45.6.11-r4 — Dynamic Zone Entry Objective Relabeling + MFE/MAE Forensics

## Purpose
This step stops the superficial patch cycle. It does not optimize PnL, disable worst symbols, or create trading rules.
It rebuilds the entry objective around the actual Dynamic Zone Exit model.

The core target becomes:

```text
P(TP1 before DSL)
```

Instead of using generic `xgb_probability`, `final_dynamic_threshold`, `opportunity_score`, `market_state`, or `strategy` as if they prove tradable edge, this step measures whether each historical entry could actually reach the free-ride target before invalidation.

## What is measured per trade

```text
MFE_R
MAE_R
LABEL_TP1_BEFORE_DSL
LABEL_DSL_BEFORE_TP1
LABEL_MFE_REACHED_1R
LABEL_MFE_REACHED_2R
LABEL_TP2_AFTER_TP1
LABEL_STRUCTURAL_TARGET_REACHABLE
LABEL_GOOD_DYNAMIC_ZONE_ENTRY
LABEL_BAD_DSL_FIRST_ENTRY
```

## Setup geometry

The module calculates:

```text
range_position_score
distance_to_range_edge_r
distance_to_structural_target_r
structural_rr
rejection_confirmation
breakout_risk_before_entry
```

For QUIET_RANGE + MEAN_REVERSION it creates explicit substates:

```text
QUIET_RANGE_EDGE_REJECTION
QUIET_RANGE_EDGE_NO_REJECTION
QUIET_RANGE_MIDDLE_NO_TRADE
QUIET_RANGE_BREAKOUT_RISK
QUIET_RANGE_UNCLEAR_GEOMETRY
```

## Why this is different
Previous steps tried to improve by adding filters, disabling cells, or moving thresholds.
This step asks whether the entry has a measurable forward path to Dynamic Zone profit:

```text
TP1 before DSL
MFE >= 1R
MAE does not break thesis first
structural target reachable before horizon
```

## Outputs

```text
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_entry_objective_dataset.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_mfe_mae_by_trade.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_setup_geometry_attribution.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_market_state_substate_diagnostics.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_feature_signal_correlation.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_target_recommendations.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_objective_label_quality.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_no_trade_reason_attribution.csv
memory\dynamic_zone_entry_objective_relabeling\dynamic_zone_entry_objective_relabeling_report.json
```

## Governance

Real Data Only. Virtual Trader Only. No live trading. No real orders. No network.
