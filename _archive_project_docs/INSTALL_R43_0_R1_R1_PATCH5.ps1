$ErrorActionPreference = "Stop"
Write-Host "Installing r43.0-r1-r1 patch5 files into current project root..."
python .\VERIFY_R43_PATCH5_VERSION.py
python -m tools.audit_r43_0_r1_r1_patch5
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch5
