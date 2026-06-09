$ErrorActionPreference = 'Stop'
$PatchRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Copy-Item -Path (Join-Path $PatchRoot 'research') -Destination . -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot 'data') -Destination . -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot 'tests') -Destination . -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot 'tools') -Destination . -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot 'docs') -Destination . -Recurse -Force
Write-Host 'Applied r55.3A patch'
