$ROOT="C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
$PY="$ROOT\.venv\Scripts\python.exe"
$MEM="$ROOT\memory\auto_edge_discovery_engine_r56"

New-Item -ItemType Directory -Force -Path $MEM | Out-Null

$p = Start-Process `
  -FilePath $PY `
  -WorkingDirectory $ROOT `
  -ArgumentList @("-u","-m","runtime.public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3","--loop","--interval-seconds","60","--allow-public-network","--ignore-dashboard-payload","--progress") `
  -RedirectStandardOutput "$MEM\r56_15_r3_stdout.log" `
  -RedirectStandardError "$MEM\r56_15_r3_stderr.log" `
  -PassThru

$p.Id | Set-Content "$MEM\r56_15_r3_runtime.pid"
$p.Id
