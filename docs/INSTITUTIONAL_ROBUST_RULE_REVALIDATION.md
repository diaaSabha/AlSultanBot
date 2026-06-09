# CleanFull v0.45.6.11-r8-r1 — Robust Rule Revalidation with Institutional Composite Score

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step revalidates robust entry rules using the approved Institutional Composite Score Engine output. It does not create real orders, does not use API keys, does not use private endpoints, and does not enable live trading.

## Design

The engine uses:

1. Zero-based parameter discipline: no fixed absolute entry thresholds.
2. Rolling percentile thresholds derived only from prior walk-forward training context.
3. Regime-conditioned thresholds by `engine_market_state`.
4. The Institutional Composite Score as the primary rule input.
5. Walk-forward validation.
6. Monte Carlo noise robustness checks.
7. Degrees-of-freedom control.

## Outputs

- `institutional_robust_rule_revalidation_report.json`
- `institutional_robust_rule_revalidation_candidates.csv`
- `institutional_robust_rule_revalidation_forward_windows.csv`
- `institutional_robust_rule_revalidation_selected_trades.csv`
- `institutional_robust_rule_revalidation_monte_carlo.csv`
- `institutional_robust_rule_revalidation_regime_thresholds.csv`

## Gates

The result is held if any of these occur:

- Selected PnL is not positive.
- Selected trade count is too low.
- OOS positive window share is too low.
- OOS degradation exceeds the configured limit.
- Monte Carlo noise pass share is too low.
- Monte Carlo decision flip rate is too high.

No PnL fallback is allowed. The engine requires trade-level PnL from the Dynamic Zone output.
