# r60.15 — Pre-Entry 7-Layer Pipeline Binding Repair

Purpose:
- Stop r60.14 from opening a paper observation from stale/cached regime state.
- Run the fresh r60.1-r60.7/r60.7-r1 pipeline before any paper observation.
- If the pipeline is APPROVED, delegate to the already approved r60.14 collector.
- If the pipeline is REJECTED, open no observation and wait for the next cycle.

Boundary:
- Paper/public only.
- No API key.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order requests.
- No real orders.
- No live trading.

Run:
python tools/audit_r60_15_pre_entry_pipeline_binding.py
python -m unittest tests.test_pre_entry_pipeline_binding_r60_15
python -u -m data.live_public_paper_observation_pipeline_bound_r60_15 --cycles 1 --sleep-seconds 0 --dry-run-no-delegate --progress
python -m unittest discover -s tests

After targeted/full PASS, use the bound runner instead of direct r60.14:
python -u -m data.live_public_paper_observation_pipeline_bound_r60_15 --cycles 60 --sleep-seconds 60 --progress
