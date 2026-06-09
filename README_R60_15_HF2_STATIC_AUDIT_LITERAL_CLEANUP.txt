# r60.15 HF2 — Static Audit Literal Cleanup

Purpose:
- Keep r60.15 HF1 behavior unchanged.
- Remove exact dangerous example literals from the r60.15 audit helper.
- Legacy global static audits scan all .py files and may fail when helper audits contain strings like private_endpoint_used=True or .create_order( as examples.
- This patch builds those forbidden patterns dynamically inside the audit helper, so it can still check them without triggering global static scans.

Files changed:
- tools/audit_r60_15_pre_entry_pipeline_binding.py

Run:
python tools/audit_r60_15_pre_entry_pipeline_binding.py
python -m unittest tests.test_pre_entry_pipeline_binding_r60_15
python -m unittest tests.test_audit_clean_full_project tests.test_market_state_labeler_validation_diagnostics tests.test_professional_labeling_architecture tests.test_professional_triple_barrier_labeler tests.test_walk_forward_failure_attribution_diagnostics
python -m unittest discover -s tests
