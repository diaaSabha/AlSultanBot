# r60.18-HF10 — Continuous Strict Runner Supervisor

Problem:
- The direct r60.18 runner can complete a short strict check and return to PowerShell after STRICT_REJECTED_NO_ENTRY.
- That means `--run-hours 24` does not reliably keep a single foreground process alive for 24h observation.

Solution:
- Add a supervisor that runs the existing strict runner in repeated short child cycles until the 24h deadline.
- It keeps strict-only mode and fixed allocation $29.40.
- It does not create orders, does not use private/signed endpoints, and does not enable live trading.
- It prevents duplicate runner processes by optionally stopping existing direct r60.18 runner processes.

Commands:
python tools/audit_r60_18_hf10_continuous_supervisor.py
python -m unittest tests.test_r60_18_hf10_continuous_supervisor

Stop duplicate direct runners:
Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object {
  $_.CommandLine -match "virtual_paper_observation_runner_r60_18"
} |
ForEach-Object {
  Stop-Process -Id $_.ProcessId -Force
}

Run supervisor:
python -u -m data.r60_18_hf10_continuous_supervisor --run-hours 24 --cycle-run-hours 0.04 --sleep-seconds 30 --allocation-usd 29.4 --stop-existing-runners --progress

Dashboard:
python -u -m data.official_dashboard_r60_18 --watch --interval 5 --progress

Server:
python -m http.server 8765
