# Step r10 Clean Restart — Install and Run

Use a clean project folder from the last approved baseline before the broken r10 repair attempts.
Do not apply this package on top of a folder where legacy audit files were already patched repeatedly.

## Recommended clean setup

```powershell
cd C:\Users\Razer\Desktop
# Re-extract or copy your last approved clean baseline here, then cd into it.
cd .\AlSultanBot_CleanFull_Rebuild_v0_45_4_2_R10_CLEAN
.\.venv\Scripts\Activate.ps1
```

Copy the package files over the project root.

## Run r10 only

```powershell
python tools\audit_step_r10_smart_growth_orchestrator_virtual_trader.py
python -m unittest tests.test_smart_growth_orchestrator_virtual_trader_review
python tools\audit_step_r10_upstream_candidate_inputs.py
python -u -m research.smart_growth_orchestrator_virtual_trader_review --overwrite --progress
```

## Final project test

```powershell
python -m unittest discover -s tests
```

If only old legacy audit tests fail, stop and do not patch r10. That is not an r10 failure.
