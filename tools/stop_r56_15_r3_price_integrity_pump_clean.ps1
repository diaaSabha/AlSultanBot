$MEM="C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2\memory\auto_edge_discovery_engine_r56"
$PIDFILE="$MEM\r56_15_r3_runtime.pid"

if (Test-Path $PIDFILE) {
  $pidText = Get-Content $PIDFILE
  if ($pidText -match "^\d+$") {
    Stop-Process -Id ([int]$pidText) -Force -ErrorAction SilentlyContinue
  }
}

Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object { $_.CommandLine -match "public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3" } |
ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
