# r60.14-FS4 Remaining Compatibility Patch

Fixes:
- Adds evaluate_bull_entry_quality() required by r59-r10 bull pullback recovery tests.
- Overrides r59 explainability dashboard summary counting so REDUCED rows are counted correctly.
- Adds fixture-mode compatibility wrapper for r59-r5 stale observation resolution tests.
- Adds audit-detail collector for remaining static audit failures.

Does not touch:
- r60.14 runtime
- r60.13-r2 exit engine baseline
- order/private/signed/live paths

Run:
python tools\apply_r60_14_fs4_remaining_compat.py
Get-ChildItem -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

Targeted:
python -m unittest tests.test_bull_pullback_recovery_entry_gate_r59_0_r10 tests.test_ledger_dashboard_explainability_r59_0_r1 tests.test_stale_observation_resolution_r59_0_r5

Audit details:
python tools\collect_r60_14_fs4_audit_failure_details.py

Full suite:
python -m unittest discover -s tests
