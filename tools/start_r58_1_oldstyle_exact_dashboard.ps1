$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
python -m dashboard.r58_1_oldstyle_exact_read_only_dashboard --serve --host 127.0.0.1 --port 8188 --auto-open
