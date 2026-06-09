# Stop only the wrong r58.1-r3 open-and-hold runner process. Does not stop r58.1-r4.
Get-CimInstance Win32_Process -Filter "name='python.exe'" |
  Where-Object { $_.CommandLine -like "*clean_24h_public_paper_runner_supervised_heartbeat_r58_1_r3*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Get-CimInstance Win32_Process -Filter "name='python.exe'" |
  Where-Object { $_.CommandLine -like "*clean_24h_public_paper_runner_supervised_heartbeat_r58_1_r3*" } |
  Select-Object ProcessId, CommandLine
