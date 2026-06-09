# r60.18-HF10d — Child Launch Repair

Root cause:
HF10 supervisor was spawning a child process using system Python and even spawning the supervisor module again.

Fix:
- Any child Python process launched by HF10 is rewritten to project .venv Python.
- Any child attempt to run data.r60_18_hf10_continuous_supervisor is rewritten to data.virtual_paper_observation_runner_r60_18.
- No orders, no private endpoints, no live trading.

Install:
python tools/apply_r60_18_hf10d_child_launch_repair.py
python tools/audit_r60_18_hf10d_child_launch_repair.py
python -m unittest tests.test_r60_18_hf10d_child_launch_repair

Hard stop old Python:
Get-CimInstance Win32_Process -Filter "name='python.exe'" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Start:
$py = "C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2\.venv\Scripts\python.exe"
& $py -u -m data.r60_18_hf10_continuous_supervisor --run-hours 24 --cycle-run-hours 0.04 --sleep-seconds 30 --allocation-usd 29.4 --stop-existing-runners --force-lock --progress
