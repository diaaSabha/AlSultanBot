# Mega Step r47.1-r2a — True Walk-Forward Optimizer + Timeframe Consistency + r47 Source Loader Repair

Version: `0.45.7.47-r47.1-r2aa`

## Purpose

This repair replaces the weak r47.1-r1 validation-style behavior with a real walk-forward optimizer:

1. Load r46.0 candidate contract.
2. Load r47.0 failure report from `memory/candidate_shadow_replay_validation`.
3. Use the same corrected default timeframe path: `15m`.
4. For each window: optimize on train, then test on OOS test only.
5. Write per-window optimized parameters, diagnostics, and candidate summaries.
6. Keep all activation and trading paths locked.

## Why r47.1-r2a exists

r47.1-r1 repaired accounting, but results showed:

- `source_r47_failure_report_loaded=False`
- `normalized_parameter_variance=0.0`
- `windows_passed=0`
- `interval=1h`

That meant the engine was still closer to fixed-parameter validation than true walk-forward hardening.

## Hard gates

- `MIN_OOS_WINDOWS_PASS = 4`
- `MIN_OOS_WIN_RATE = 0.52`
- `MIN_OOS_PROFIT_FACTOR = 1.20`
- `MAX_OOS_DRAWDOWN_R = 15.0`
- `MAX_PARAMS_VARIANCE = 0.05`

The variance gate is not relaxed.

## Governance

This step does not activate runtime, does not publish Kelly parameters, does not change capital, does not submit orders, and does not use private/signed endpoints.


R2A hotfix: aligned RANGE_POSITION_GRID with the enforced unittest grid [0.22, 0.26, 0.30, 0.34, 0.38]. No gates were relaxed and no runtime activation was added.
