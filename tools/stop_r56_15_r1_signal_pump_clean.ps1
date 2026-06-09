$MEM="C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2\memory\auto_edge_discovery_engine_r56"
$PIDFILE="$MEM\r56_15_r1_signal_pump.pid"
if (Test-Path $PIDFILE) {
  $pidValue = Get-Content $PIDFILE
  if ($pidValue -match "^\d+$") {
    Stop-Process -Id ([int]$pidValue) -Force -ErrorAction SilentlyContinue
    Write-Output "stopped r56.15-r1 signal pump PID=$pidValue"
  }
}
