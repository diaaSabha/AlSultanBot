# CleanFull v0.45.6.11-r3 — Robust Entry Rule Redesign

Scope: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step reviews entry rules after the Professional Dynamic Zone Exit Engine and the failed forward test of simple worst-cell disabling.

It deliberately avoids:

- symbol-specific hard deletes,
- PnL-only worst-cell disabling,
- live trading,
- API keys,
- private endpoints,
- order creation.

The review evaluates interpretable entry rules based on:

- XGBoost probability,
- dynamic margin (`xgb_probability - final_dynamic_threshold`),
- initial risk in ATR units,
- structural reward/risk reachability,
- stricter quiet-range mean-reversion geometry.

Output decision `ROBUST_ENTRY_RULE_REDESIGN_READY_FOR_FORWARD_REVALIDATION` means only that a candidate exists for forward validation. It is not production approval.
