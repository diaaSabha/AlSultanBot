# r48.9 — Operator-Approved Pre-Paper Profitability Replay Gate

## Purpose

This step tests whether the frozen r48 pipeline shows positive replay economics before any controlled paper pilot start package is allowed.

## Boundaries

- Public data only.
- Frozen pipeline constants.
- No parameter tuning during replay.
- No paper start.
- No paper orders.
- No real orders.
- No private endpoints.
- No signed requests.
- No API keys.
- No live trading.
- No XGBoost retraining.

## Required source

The step reads:

`memory/operator_signoff_controlled_paper_pilot/r48_8_operator_approval_report.json`

The source must show r48.8-r3 explicit operator approval.

## Acceptance gates

- `closed_replay_trade_count >= 100`
- `profit_factor >= 1.15`
- `expectancy_r > 0.03`
- `max_drawdown_percent <= 8.0`
- `false_entry_rate <= 0.40`
- `top_symbol_profit_concentration <= 0.35`
- `top_regime_profit_concentration <= 0.60`
- `symbol_non_negative_rate >= 0.60`
- `fees_and_slippage_included=True`
- `no_parameter_tuning_during_replay=True`

## Outputs

- `r48_9_public_data_manifest.csv`
- `r48_9_replay_trades.csv`
- `r48_9_replay_summary.csv`
- `r48_9_symbol_attribution.csv`
- `r48_9_regime_attribution.csv`
- `r48_9_pre_paper_profitability_replay_report.json`

## Decision behavior

If the replay passes, the next start package may be reviewed.
If it fails, controlled paper pilot start remains blocked and remediation is required.
If the sample is insufficient, the result is HELD, not PASSED.
