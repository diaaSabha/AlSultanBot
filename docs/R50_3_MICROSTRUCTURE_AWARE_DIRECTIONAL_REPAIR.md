# r50.3 — Microstructure-Aware Directional Repair + Regime-Isolated Micro-Horizon Replay

## Scope

This Mega Step implements a fixed redesign iteration after r50.2 attributed the r50.1 failure to directional alpha inversion/lag, OFI inversion, adverse maker selection, and high-volatility toxicity.

It is still review-only. It does not create runtime configuration, does not publish parameters, does not create order intents, does not start paper trading, and does not use network/private endpoints.

## Fixed Hypotheses

r50.3 tests exactly three new alpha repair candidates:

1. `MID_VOLATILITY_MICRO_MAKER_REVERSION`
2. `OFI_SPIKE_EXHAUSTION_FADE`
3. `CANCEL_IF_TOUCHED_L2_GUARDED_MAKER`

These are fixed models, not grid-searched variants.

## Core Protocol

- High-volatility rows are hard-blocked from trading.
- Mid-volatility isolation is enforced.
- OFI spike is treated as possible exhaustion/fade, not direct continuation.
- Micro-horizon is fixed at 3 information-bar events.
- A 6-event horizon is reported only as diagnostic backup and is not selected for runtime.
- Maker execution is simulated only; no real maker order is created.
- Cancel-if-touched guard simulates canceling a resting maker fill when toxic conditions appear.

## Success Gates

A candidate can pass only if all of these are true:

- `pnl_gross_usd > 0`
- `pnl_net_usd > 0`
- `cost_drag_percent < 20%`
- `trade_count >= 30`
- `gross_win_rate_percent >= 52%`
- `post_cost_net_win_rate_percent >= 50%`
- `high_volatility_trade_count = 0`
- drawdown remains below the fixed gate

## Outputs

- `memory/information_bar_microstructure_repair_r50_3/r50_3_microstructure_directional_repair_report.json`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_console_surgical_summary.txt`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_candidate_microstructure_survival_summary.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_microstructure_replay_trades.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_microstructure_alpha_decisions.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_cancel_if_touched_guard_audit.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_regime_isolation_audit.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_micro_horizon_diagnostic.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_source_status.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_integrity_audit.csv`
- `memory/information_bar_microstructure_repair_r50_3/r50_3_feature_contract_audit.csv`

## Governance

- No tuning
- No grid search
- No runtime parameter publishing
- No orders
- No paper start
- No API key
- No private endpoints
- No signed requests
- No live trading
