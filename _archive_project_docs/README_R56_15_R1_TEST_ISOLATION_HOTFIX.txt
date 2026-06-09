r56.15-r1 Full Suite Test Isolation Hotfix

Apply this package on top of r56.15-r1.
It replaces only:
  tests/test_live_public_paper_signal_pump_r56_15_r1.py

Reason:
  The first r56.15-r1 test file used process-wide cwd manipulation in tests.
  That can contaminate legacy audit tests when the full suite runs.

Run:
  python tools/audit_r56_15_r1_live_public_paper_signal_pump.py
  python -m unittest tests.test_live_public_paper_signal_pump_r56_15_r1
  python -u -m data.live_public_paper_signal_pump_r56_15_r1 --overwrite-output --progress --once --local-public-fallback
  python -m unittest discover -s tests
