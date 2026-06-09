# r60.18-HF10c — System Python Kill Switch

This patch fixes the repeated duplicate supervisor problem:
- If r60_18_hf10_continuous_supervisor is launched by system Python from AppData, it exits immediately with code 88.
- Only project .venv Python is allowed to run the supervisor.

Install:
python tools/apply_r60_18_hf10c_system_python_kill_switch.py
python tools/audit_r60_18_hf10c_system_python_kill_switch.py
python -m unittest tests.test_r60_18_hf10c_system_python_kill_switch

Hard stop all old Python:
Get-CimInstance Win32_Process -Filter "name='python.exe'" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Start only:
$py = "C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2\.venv\Scripts\python.exe"
& $py -u -m data.r60_18_hf10_continuous_supervisor --run-hours 24 --cycle-run-hours 0.04 --sleep-seconds 30 --allocation-usd 29.4 --stop-existing-runners --force-lock --progress
