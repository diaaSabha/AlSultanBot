# CleanFull v0.45.6.11-r5 — MFE/MAE Opportunity Scorer + Dynamic Zone Entry Quality Engine

This step implements the requested professional Opportunity Score engine tied directly to Dynamic Zone Entry objectives.

## Purpose

The engine replaces generic / shape-based opportunity scoring with a price-path efficiency framework:

- MFE_Ratio: how far the price moved toward TP1 relative to the TP1 distance.
- MAE_Ratio: how much risk was consumed relative to the DSL distance.
- Efficiency_Score: MFE_Ratio divided by MAE_Ratio + epsilon.
- Predictive OpScore: AI probability multiplied by historical efficiency for similar setups and reduced by volatility penalty.

## Mathematical definitions

For LONG:

```text
MFE_Ratio = (Max_Price_Reached - Entry_Price) / (TP1 - Entry_Price)
MAE_Ratio = (Entry_Price - Min_Price_Reached) / (Entry_Price - DSL)
Efficiency_Score = MFE_Ratio / (MAE_Ratio + epsilon)
```

For SHORT the favorable and adverse directions are reversed.

Predictive opportunity score:

```text
OpScore = (W1 * AI_Prob) * (W2 * mu_MFE / (mu_MAE + epsilon)) * (1 - Volatility_Penalty)
Normalized to 0..100
```

## Execution Matrix

```text
OpScore > 85       => SNIPER_SETUP, 100% virtual size, TP1 expansion allowed
50 < OpScore <= 85 => STANDARD_SETUP, 50% virtual size, strict DSL
OpScore <= 50      => TRASH_SETUP_VETO, reject signal
```

## Outputs

```text
mfe_mae_historical_efficiency_trades.csv
mfe_mae_efficiency_profile_by_market_state.csv
mfe_mae_efficiency_profile_by_strategy.csv
mfe_mae_efficiency_profile_by_symbol_timeframe.csv
mfe_mae_efficiency_profile_by_dynamic_zone_substate.csv
mfe_mae_predictive_opportunity_scores.csv
mfe_mae_execution_matrix_decisions.csv
mfe_mae_feature_truth_report.csv
mfe_mae_opportunity_scorer_report.json
```

## Governance

Real Data Only. Virtual Trader Only. No real money execution. No real orders. No live trading. No API keys. No private endpoints. No network.
