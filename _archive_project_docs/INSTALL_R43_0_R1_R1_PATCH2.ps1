$ErrorActionPreference = "Stop"
Write-Host "Installing r43.0-r1-r1 patch2 into current project root..."
$root = Get-Location
if (-not (Test-Path (Join-Path $root "research"))) { throw "Run this from the project root that contains the research folder." }
if (-not (Test-Path (Join-Path $root "tests"))) { throw "Run this from the project root that contains the tests folder." }
Write-Host "Project root: $root"
python .\VERIFY_R43_PATCH2_VERSION.py
python -m tools.audit_r43_0_r1_r1_patch2
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch2
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
