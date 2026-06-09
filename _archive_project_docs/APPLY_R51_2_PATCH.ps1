$ErrorActionPreference = "Stop"
$Root = Get-Location
$PatchRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Files = @(
  "research\direction_brain_gate_reconstruction_r51_2.py",
  "data\direction_brain_gate_reconstruction_r51_2.py",
  "tests\test_direction_brain_gate_reconstruction_r51_2.py",
  "tools\audit_r51_2_direction_brain_gate_reconstruction.py",
  "docs\R51_2_DIRECTION_BRAIN_GATE_RECONSTRUCTION.md"
)
foreach ($Rel in $Files) {
  $Source = Join-Path $PatchRoot $Rel
  $Target = Join-Path $Root $Rel
  $TargetDir = Split-Path -Parent $Target
  if (!(Test-Path $TargetDir)) { New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null }
  Copy-Item -Path $Source -Destination $Target -Force
  Write-Host "patched $Rel"
}
Write-Host "R51.2 patch applied."
