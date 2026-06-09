# CleanFull v0.45.6.11-r9-r9 — RSO Symbol Concentration Repair + Multi-Symbol Robustness Validation

Real Data Only / Virtual Trader Only / No Real Money Execution.

This step preserves the full-literal Rule Selection Objective architecture:

- Alpha Pool with 12 independent rule arms.
- Fitness objective: `Fitness_rule = E[R] / sigma_R - (lambda * MaxDD_recent) - C_execution`.
- Contextual Multi-Armed Bandit using UCB1.
- Regime-conditioned constraints / veto masks.
- Correlation Matrix Filter across all rule pairs.
- Exploration Size Proxy for under-tested arms as virtual diagnostics only.
- Rule-level fitness history.

## r9-r9 additions

r9-r8 proved that the CMAB engine works, but the selected PnL remained concentrated in one symbol. r9-r9 adds symbol-concentration repair and multi-symbol robustness validation without changing the CMAB philosophy.

New diagnostics:

- BTC-only PnL.
- Non-BTC PnL.
- Non-top-symbol PnL.
- Self-consistent top-symbol contribution cap.
- Symbol-adjusted selected trades.
- Equal-symbol diagnostic.
- Multi-symbol robustness pass/fail.

The symbol concentration control is virtual diagnostics only. It does not create orders, does not publish parameters, and does not enable live trading.

## Outputs

- `rule_selection_objective_selected_trades.csv`
- `rule_selection_objective_symbol_adjusted_selected_trades.csv`
- `rule_selection_objective_symbol_concentration_report.csv`
- `rule_selection_objective_multi_symbol_robustness_report.json`
- `rule_selection_objective_forward_windows.csv`
- `rule_selection_objective_monte_carlo.csv`
- `rule_selection_objective_rule_fitness_history.csv`
- `rule_selection_objective_cmab_report.json`

## Command

```powershell
python tools\audit_rule_selection_objective_cmab.py
python -m unittest tests.test_rule_selection_objective_cmab_static
python -u -m research.rule_selection_objective_cmab_engine --composite-input-dir memory\institutional_composite_score_engine --dynamic-zone-input-dir memory\true_dynamic_zone_entry_engine --opportunity-input-dir memory\mfe_mae_opportunity_scorer --output-dir memory\rule_selection_objective_cmab --overwrite --progress
```
