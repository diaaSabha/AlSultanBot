$ErrorActionPreference = "Stop"
Write-Host "Installing r43.0-r1-r1 patch3 legacy contract repair..."
python .\VERIFY_R43_PATCH3_VERSION.py
python -m tools.audit_r43_0_r1_r1_patch3
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch3
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
Write-Host "Patch3 targeted checks completed. Now run: python -m unittest discover -s tests"
