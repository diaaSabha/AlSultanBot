
$ErrorActionPreference = "Stop"
$root = Get-Location
$files = @(
  "research/bybit_derivatives_walk_forward_oos_validation_r55_4.py",
  "data/bybit_derivatives_walk_forward_oos_validation_r55_4.py",
  "tests/test_bybit_derivatives_walk_forward_oos_validation_r55_4.py",
  "tools/audit_r55_4_bybit_derivatives_walk_forward_oos_validation.py",
  "docs/BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_R55_4.md"
)
foreach ($file in $files) {
  $src = Join-Path $PSScriptRoot $file
  $dst = Join-Path $root $file
  $dir = Split-Path $dst -Parent
  if (!(Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
  Copy-Item -Force $src $dst
}
Write-Host "R55.4 patch applied."
