# CleanFull v0.45.6.5 — Expanded Dynamic Threshold Revalidation

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step revalidates dynamic opportunity thresholds on the expanded replay sample created by v0.45.6.4. It does not run live trading, does not create real orders, and does not require API keys.

The engine reads the expanded replay output folder and uses:

- expanded replay report
- expanded intraday opportunity scoring outputs
- expanded strategy-state disable matrix
- expanded strategy-state edge attribution

It computes regime-aware thresholds per enabled cell:

`engine_market_state + selected_strategy + symbol + timeframe`

Manual values are guardrails only. Actual thresholds are selected from observed cell performance, score distribution, false-entry risk, reward/risk, timing quality, and historical virtual-trader outcomes.

Outputs:

- `expanded_dynamic_threshold_matrix.csv`
- `expanded_score_band_performance_by_regime.csv`
- `expanded_dynamic_threshold_cell_attribution.csv`
- `expanded_dynamic_threshold_decisions.csv`
- `expanded_dynamic_threshold_virtual_trader_decisions.csv`
- `expanded_dynamic_threshold_comparison_summary.csv`
- `expanded_dynamic_threshold_revalidation_report.json`

Decision logic:

- READY if dynamic thresholds remain positive, keep enough virtual trades, and improve over expanded opportunity scoring without falling below the edge-disable floor.
- HELD if no dynamic cell exists, too few virtual trades remain, PnL is not positive, opportunity improvement fails, or edge-disable floor is underperformed.
