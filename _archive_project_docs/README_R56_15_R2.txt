r56.15-r2 — Paper Signal Lifecycle + De-Dup + Position State Repair

Install by extracting/copying this package into the project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run:
python tools/audit_r56_15_r2_paper_signal_lifecycle_dedup.py
python -m unittest tests.test_paper_signal_lifecycle_dedup_r56_15_r2
python -u -m data.paper_signal_lifecycle_dedup_r56_15_r2 --overwrite-output --progress --once --local-public-fallback
python -m unittest discover -s tests

Runtime after PASS:
.\tools\start_r56_15_r2_lifecycle_pump_clean.ps1

Manual runtime:
.\.venv\Scripts\python.exe -u -m runtime.paper_signal_lifecycle_dedup_r56_15_r2 --loop --interval-seconds 60 --allow-public-network --ignore-dashboard-payload --progress

This step does not create paper orders, real orders, private/signed requests, or live trading.
