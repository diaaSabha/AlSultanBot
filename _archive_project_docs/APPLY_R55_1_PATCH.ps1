param(
    [string]$ProjectRoot = "."
)

$ErrorActionPreference = "Stop"
$PatchRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Resolve-Path $ProjectRoot

$dirs = @("research", "data", "tests", "tools", "docs")
foreach ($dir in $dirs) {
    if (!(Test-Path (Join-Path $ProjectRoot $dir))) {
        New-Item -ItemType Directory -Path (Join-Path $ProjectRoot $dir) | Out-Null
    }
}

Copy-Item -Path (Join-Path $PatchRoot "research\*") -Destination (Join-Path $ProjectRoot "research") -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot "data\*") -Destination (Join-Path $ProjectRoot "data") -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot "tests\*") -Destination (Join-Path $ProjectRoot "tests") -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot "tools\*") -Destination (Join-Path $ProjectRoot "tools") -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot "docs\*") -Destination (Join-Path $ProjectRoot "docs") -Recurse -Force
Copy-Item -Path (Join-Path $PatchRoot "README_R55_1_PATCH.md") -Destination (Join-Path $ProjectRoot "README_R55_1_PATCH.md") -Force

Write-Host "Applied AlSultanBot r55.1 patch."
