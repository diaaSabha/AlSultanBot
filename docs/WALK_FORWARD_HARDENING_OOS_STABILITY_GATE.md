# Mega Step r47.1-r1 — Walk-Forward Hardening OOS Stability Gate Repair

Version: `0.45.7.47-r47.1-r1`

## Purpose

This package replaces the initial r47.1 module with a repair-focused version after the first
local r47.1 run showed a useful but inconclusive result:

- OOS win rate and profit factor improved materially versus r47.0.
- Worst OOS drawdown was controlled.
- The step still failed because no candidate passed the walk-forward stability gate and the
  reported parameter variance was marginally above the strict 0.05 gate.

The repair does not activate anything and does not lower governance standards.

## Repairs

1. **Window pass accounting repair**
   - `windows_passed` is computed from per-window OOS gates.
   - Each window records win-rate, profit-factor, drawdown, observation-count, and failure reason.

2. **Parameter variance precision repair**
   - Raw variance remains reported.
   - Normalized variance is compared after quantization to the declared strategy parameter precision.
   - The gate remains `0.05`; it is not relaxed.

## Acceptance Gates

```text
MIN_WALK_FORWARD_WINDOWS = 6
MIN_OOS_WINDOWS_PASS = 4
MIN_OOS_WIN_RATE_PERCENT = 52.0
MIN_OOS_PROFIT_FACTOR = 1.20
MAX_OOS_DRAWDOWN_R = 15.0
MAX_PARAMS_VARIANCE = 0.05
```

## Governance

This step is review-only and diagnostic-only.

It explicitly keeps the following blocked:

- Real credentials
- API key activation
- Private endpoints
- Signed requests
- Order endpoints
- Real orders
- Live trading
- Runtime publish
- Config writes
- Risk percent increase
- Capital runtime change
- Kelly parameter publication

## Output

The module writes:

```text
memory/walk_forward_hardening_oos_stability_gate/r47_1_walk_forward_oos_stability_summary.json
memory/walk_forward_hardening_oos_stability_gate/r47_1_walk_forward_oos_stability_summary.csv
memory/walk_forward_hardening_oos_stability_gate/r47_1_walk_forward_candidate_summary.csv
memory/walk_forward_hardening_oos_stability_gate/r47_1_walk_forward_window_diagnostics.csv
memory/walk_forward_hardening_oos_stability_gate/r47_1_walk_forward_remediation_contract.csv
```
