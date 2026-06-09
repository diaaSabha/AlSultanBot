$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
if (Test-Path ".\.venv\Scripts\Activate.ps1") { . .\.venv\Scripts\Activate.ps1 }
python -m dashboard.r58_1_oldstyle_read_only_dashboard --host 127.0.0.1 --port 8186 --refresh-seconds 5 --open-browser
