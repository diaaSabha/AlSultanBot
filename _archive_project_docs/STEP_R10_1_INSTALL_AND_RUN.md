# Install and Run — Step r10.1

Copy this package over the project root, then run:

```powershell
python tools\apply_step_r10_1_legacy_test_suite_stabilization.py
python tools\audit_step_r10_1_legacy_test_suite_stabilization.py
python -m unittest tests.test_exit_rr_pnl_integrity_repair_static
python -m unittest discover -s tests
```

If the full suite still fails, run the specific failing tests only and send the output.
