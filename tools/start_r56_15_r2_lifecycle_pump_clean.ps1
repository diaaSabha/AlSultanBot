$ROOT="C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
$PY="$ROOT\.venv\Scripts\python.exe"
$MEM="$ROOT\memory\auto_edge_discovery_engine_r56"

$p = Start-Process `
  -FilePath $PY `
  -WorkingDirectory $ROOT `
  -ArgumentList @("-u","-m","runtime.paper_signal_lifecycle_dedup_r56_15_r2","--loop","--interval-seconds","60","--allow-public-network","--ignore-dashboard-payload","--progress") `
  -RedirectStandardOutput "$MEM\r56_15_r2_lifecycle_stdout.log" `
  -RedirectStandardError "$MEM\r56_15_r2_lifecycle_stderr.log" `
  -PassThru

$p.Id | Set-Content "$MEM\r56_15_r2_lifecycle_pump.pid"
$p.Id
