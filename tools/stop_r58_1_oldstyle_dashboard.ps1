Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*r58_1_oldstyle_read_only_dashboard*" } | Stop-Process -Force
