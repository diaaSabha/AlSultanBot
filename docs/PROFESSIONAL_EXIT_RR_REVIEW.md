# CleanFull v0.45.6.7-r5-r4 — True Dynamic Zone Entry + MFE/MAE Objective Alignment + Lower-Bound Diagnostics

Scope: Real Data Only, Virtual Trader Only, No Real Money Execution.

This patch repairs the r5-r2 mismatch between the MFE/MAE Opportunity Scorer and the True Dynamic Zone engine.

## Repairs

1. **TP1/DSL objective alignment**
   - The MFE/MAE scorer's `dsl_price` and `tp1_price` are loaded from `mfe_mae_predictive_opportunity_scores.csv`.
   - `DynamicZoneExit` uses those objective levels as the initial DSL and TP1 objective whenever available.
   - The report emits `objective_alignment_coverage_percent`.

2. **Geometry gate becomes diagnostic after MFE/MAE pass**
   - The old Dynamic Zone geometry gate no longer silently vetoes scorer-approved entries unless there is an invalid risk/OHLC condition.
   - Bypasses are recorded in `true_dynamic_zone_gate_rejection_diagnostics.csv` and in `geometry_gate_bypassed_after_mfe_mae_pass_count`.

3. **Same-candle lower-bound lookahead prevention**
   - The engine evaluates lower-bound penetration against the previously known virtual floor before updating the floor from the current candle close.
   - This prevents newly tightened floors from retroactively causing exits inside the same candle.

4. **Lower-bound diagnostics**
   - Saves `true_dynamic_zone_lower_bound_diagnostics.csv` with pre-update/post-update floor distances in R.
   - Reports hard exits before TP1 and before the first favorable move.

5. **Diagnostic variants manifest**
   - Saves `true_dynamic_zone_alignment_variant_diagnostics.csv` for diagnostic-only follow-up variants:
     `NO_TIME_DECAY_BEFORE_TP1`, `NO_VACUUM_BEFORE_TP1`, `AI_CONVICTION_NEUTRAL`, and `MFE_MAE_DSL_LOCKED`.

No real orders, no API keys, no private endpoints, no live trading.


## r5-r4 Objective Alignment Hard Repair

This patch hard-locks DynamicZoneExit TP1/DSL to the MFE/MAE scorer objective when available. It prevents TP1 reconstruction, adds locked TP1 execution, scopes diagnostics to accepted trades/MFE-MAE gate pass rows, and emits blockers for COUNTER_SCOPE_INCONSISTENCY, TP1_DSL_ALIGNMENT_FAILED, and OBJECTIVE_ALIGNMENT_BELOW_MINIMUM.
