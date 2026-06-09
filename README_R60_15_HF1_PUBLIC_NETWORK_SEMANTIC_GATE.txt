# r60.15 HF1 — Public Network + Semantic Layer Gate

Why:
- r60.15 base correctly prevented direct r60.14 entry.
- But r60.1 was called without --allow-public-network, causing empty snapshot and SIDEWAYS fallback.
- Also layer_reports marked callable completion as passed even when r60_x_passed was false.

Fix:
- r60.1 precheck is run with --allow-public-network.
- Each layer has a semantic pass key, such as r60_1_passed, r60_2_passed, r60_7_r1_passed.
- r60.14 delegation remains blocked unless the full fresh pipeline semantically passes.

Run:
python tools/audit_r60_15_pre_entry_pipeline_binding.py
python -m unittest tests.test_pre_entry_pipeline_binding_r60_15
python -u -m data.live_public_paper_observation_pipeline_bound_r60_15 --cycles 1 --sleep-seconds 0 --dry-run-no-delegate --progress
python -m unittest discover -s tests
