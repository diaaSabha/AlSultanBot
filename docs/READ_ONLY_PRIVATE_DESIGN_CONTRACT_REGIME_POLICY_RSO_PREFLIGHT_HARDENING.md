# Mega Step r40.0

Read-Only Private Design Contract + Regime-Specific Policy Review + RSO Dependency Preflight Hardening.

Design Review Only. No API key loading, no private endpoint execution, no signed requests, no orders, no live trading.

This step:
- freezes read-only private design contracts
- creates regime-specific policy review for failed regimes
- defines WATCH/MICRO/NO-TRADE style policy actions for failed regimes
- hardens RSO artifact dependency preflight
- defines checkpoint order rules to stop repeated premature HELD_FOR_REPAIR patterns
