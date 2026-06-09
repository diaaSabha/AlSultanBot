# Mega Step r47.1-r2c — Production Assert Cleanup + Candidate Scope Repair + True Walk-Forward Optimizer

This hotfix keeps the r47.1-r2 true walk-forward optimizer, but repairs two technical issues found during local validation:

1. Project-wide clean audit compatibility: the step-local audit no longer contains raw private/order/security token literals that can trip static project scans.
2. Candidate scope repair: when the r47.0 report exposes a replay candidate count, r47.1-r2c caps the r46 candidate contract to that replay scope and prevents silent expansion from the two r47 replayed candidates into the broader nine-symbol universe.

No gates are relaxed. No runtime, risk, capital, Kelly, private endpoint, credential, order, or live trading activation is allowed.
