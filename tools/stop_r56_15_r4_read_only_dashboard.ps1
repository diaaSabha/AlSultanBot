Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object { $_.CommandLine -match "r56_15_r3_read_only_dashboard" } |
ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
