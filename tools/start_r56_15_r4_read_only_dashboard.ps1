$ROOT="C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
Set-Location $ROOT
& .\.venv\Scripts\Activate.ps1
& .\.venv\Scripts\python.exe -u -m dashboard.r56_15_r3_read_only_dashboard --serve --port 8182 --auto-open
