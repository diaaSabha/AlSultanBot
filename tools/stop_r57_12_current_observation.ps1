Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object { $_.CommandLine -match "autoedge_24h_controlled_paper_portfolio_observation_r57_12" -or $_.CommandLine -match "autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1" } |
ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
