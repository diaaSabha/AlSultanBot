$ROOT="C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
$MEM="$ROOT\memory\auto_edge_discovery_engine_r56"
$PID_FILE="$MEM\r56_15_r2_lifecycle_pump.pid"

if (Test-Path $PID_FILE) {
    $pidValue = Get-Content $PID_FILE
    if ($pidValue -match "^\d+$") {
        Stop-Process -Id ([int]$pidValue) -Force -ErrorAction SilentlyContinue
    }
}

Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object { $_.CommandLine -match "paper_signal_lifecycle_dedup_r56_15_r2" } |
ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
