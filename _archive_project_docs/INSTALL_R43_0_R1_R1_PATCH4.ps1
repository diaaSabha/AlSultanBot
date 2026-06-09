Write-Host "r43.0-r1-r1 patch4 installed files should overwrite research/, tests/, tools/, docs/ from project root."
python .\VERIFY_R43_PATCH4_VERSION.py
python -m tools.audit_r43_0_r1_r1_patch4
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch4
python -m unittest tests.test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
