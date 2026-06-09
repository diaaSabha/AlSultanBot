# Run this from the project root: C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2
$ErrorActionPreference = "Stop"

Write-Host "Running r51.0 audit..."
python tools/audit_r51_edge_evidence_reconstruction.py

Write-Host "Running r51.0 unit test..."
python -m unittest tests.test_edge_evidence_reconstruction_r51

Write-Host "Optional next commands:"
Write-Host "python -u -m data.extended_public_aggtrade_collection_r51 --overwrite-output --progress --smoke"
Write-Host "python -u -m data.extended_public_aggtrade_collection_r51 --overwrite-output --progress --target-trades-per-symbol 1000000 --max-pages-per-symbol 1100"
Write-Host "python -u -m data.edge_evidence_reconstruction_r51 --overwrite-output --progress"
