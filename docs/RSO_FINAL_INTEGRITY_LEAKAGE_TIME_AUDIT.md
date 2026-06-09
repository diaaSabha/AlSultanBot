# CleanFull v0.45.6.11-r9-r10-r1 — RSO Final Integrity + Leakage + Time Concentration Audit

Mode: Real Data Only / Virtual Trader Only / No Real Money Execution.

This step does not change the Rule Selection Objective, the Alpha Pool, the CMAB/UCB1 selector, the Dynamic Zone engine, or the MFE/MAE Opportunity Scorer. It audits the approved r9-r9 RSO output before any higher approval.

## Audit Scope

1. **PnL Reconciliation**
   - Reconciles `rule_selection_objective_selected_trades.csv` against `rule_selection_objective_cmab_report.json`.
   - Reconciles forward-window PnL against selected-trade PnL.

2. **Time Concentration**
   - Uses timestamp/date fields when available.
   - Falls back to deterministic row-order windows when timestamp fields are not available.
   - Blocks if one time window explains too much positive PnL.

3. **Top Trade Concentration**
   - Measures top trade contribution and top 10 trade contribution.
   - Blocks if performance is dominated by a small number of trades.

4. **Rule Contribution Concentration**
   - Measures contribution by selected CMAB rule arm.
   - Blocks if one rule explains too much PnL or too much selection share.

5. **Leakage Audit**
   - Scans selection-control columns for suspicious future/outcome/PnL tokens.
   - Allows post-trade PnL columns as audit outputs.
   - Verifies CMAB online-order integrity through rule fitness history step order.

6. **Symbol-Adjusted Diagnostic-Only Audit**
   - Confirms that symbol-adjusted PnL remains a separate diagnostic artifact.
   - Confirms official selected PnL is not overwritten by the concentration repair.

7. **Governance Locks**
   - No orders.
   - No real money execution.
   - No live trading.
   - No API keys.
   - No private endpoints.
   - No signed requests.
   - No network.

## Command

```powershell
python tools\audit_rso_final_integrity_audit.py
python -m unittest tests.test_rso_final_integrity_audit_static
python -u -m research.rso_final_integrity_audit_engine --rso-input-dir memory\rule_selection_objective_cmab --output-dir memory\rso_final_integrity_audit --overwrite --progress
```

## Key Output Fields

- `rso_final_integrity_status`
- `rso_final_integrity_decision`
- `pnl_reconciliation_passed`
- `forward_window_reconciliation_passed`
- `time_concentration_passed`
- `top_trade_concentration_passed`
- `rule_contribution_concentration_passed`
- `leakage_column_audit_passed`
- `cmab_online_order_integrity_passed`
- `symbol_adjusted_diagnostic_only_passed`
- `blocker_summary`


## r9-r10-r1 Fix

Repairs symbol-adjusted diagnostic-only audit to read the official r9-r9 columns `symbol_adjusted_pnl_points` and `symbol_adjusted_pnl_r` instead of falling back to official `selected_rule_pnl_points`.
