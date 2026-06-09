# CleanFull v0.45.6.8 — Exit/R:R Optimization + Integrity Audit

Scope: **Real Data Only / Virtual Trader Only / No Real Money Execution**.

This step consumes the outputs of CleanFull v0.45.6.7-r2 Professional Forward-Looking Exit/R:R Review and performs a safety-first integrity audit before any further optimization is trusted.

## What it checks

- Source decision is `PROFESSIONAL_EXIT_RR_REVIEW_READY_FOR_EXIT_OPTIMIZATION`.
- Review rows per virtual trade are within a defined integrity bound.
- No columns indicating future/lookahead leakage are present.
- Same-timestamp exits are not pathologically concentrated.
- Hard-exit and choppy-override shares are reviewed.
- Row-level PnL is reconciled against the source report.
- Real money execution, real order requests, live trading, and API keys remain disabled.

## What it optimizes

It tests conservative exit variants over the existing virtual trade journal:

- `BASELINE_REPLAY`
- `STRICT_EV_PROTECTION`
- `PROFIT_PROTECTION_TIGHT_TRAIL`
- `BREATHING_ROOM_QUIET_STATE`
- `DRAW_DOWN_DEFENSIVE_EXIT`

If no variant improves the v0.45.6.7-r2 source Exit/R:R result, the source baseline is locked rather than replaced.

## Outputs

- `exit_rr_integrity_audit.csv`
- `exit_rr_optimization_variants.csv`
- `exit_rr_optimized_virtual_trader_decisions.csv`
- `exit_rr_optimization_cell_attribution.csv`
- `exit_rr_optimization_comparison_summary.csv`
- `exit_rr_optimization_integrity_report.json`

## Run

```powershell
python -m pip install -r requirements-exit-rr-optimization-integrity.txt
python tools\audit_exit_rr_optimization_integrity_audit.py
python -m unittest tests\test_exit_rr_optimization_integrity_static.py
python -u -m research.exit_rr_optimization_integrity_engine --professional-input-dir memory\professional_exit_rr_review --output-dir memory\exit_rr_optimization_integrity_audit --overwrite --progress
```

No order submission code is present. This step does not use Binance private endpoints, signed requests, API keys, or live trading.
