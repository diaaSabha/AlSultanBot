$ROOT="C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
$PY="$ROOT\.venv\Scripts\python.exe"
$MEM="$ROOT\memory\auto_edge_discovery_engine_r56"

$p = Start-Process `
  -FilePath $PY `
  -WorkingDirectory $ROOT `
  -ArgumentList @("-u","-m","runtime.live_public_paper_signal_pump_r56_15_r1","--loop","--interval-seconds","60","--local-public-fallback","--progress") `
  -RedirectStandardOutput "$MEM\r56_15_r1_signal_pump_stdout.log" `
  -RedirectStandardError "$MEM\r56_15_r1_signal_pump_stderr.log" `
  -PassThru

$p.Id | Set-Content "$MEM\r56_15_r1_signal_pump.pid"
Write-Output "r56.15-r1 signal pump started PID=$($p.Id)"
