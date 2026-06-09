# r56.15-r1 Full Suite Test Isolation Hotfix

This hotfix changes only `tests/test_live_public_paper_signal_pump_r56_15_r1.py`.
It removes process-wide `os.chdir()` and `os.getcwd()` patching from the r56.15-r1 tests.

Runtime behavior is unchanged:
- no API key
- no private endpoint
- no signed request
- no order endpoint
- no paper order request
- no real order request
- no live trading

Validation order:

```powershell
python tools/audit_r56_15_r1_live_public_paper_signal_pump.py
python -m unittest tests.test_live_public_paper_signal_pump_r56_15_r1
python -u -m data.live_public_paper_signal_pump_r56_15_r1 --overwrite-output --progress --once --local-public-fallback
python -m unittest discover -s tests
```
