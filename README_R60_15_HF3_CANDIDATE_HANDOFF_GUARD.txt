# r60.15 HF3 — Candidate Handoff Guard

Why:
- r60.15 selected BNBUSDT TREND_BULL_LONG.
- r60.14 opened BTCUSDT TREND_BULL_LONG.
- That proves r60.15 -> r60.14 delegation is unbound.

Fix:
- r60.15 still runs the fresh pre-entry pipeline.
- If pipeline approves a candidate, r60.15 creates:
  memory/institutional_runner_v2/r60_15_bound_candidate_contract_latest.json
- r60.15 blocks direct unbound r60.14 delegation by default.
- Existing r60.14 observations can be checked with --guard-only; mismatched observations are marked invalid for review.

Run:
python tools/audit_r60_15_pre_entry_pipeline_binding.py
python -m unittest tests.test_pre_entry_pipeline_binding_r60_15
python -u -m data.live_public_paper_observation_pipeline_bound_r60_15 --guard-only --progress
python -u -m data.live_public_paper_observation_pipeline_bound_r60_15 --cycles 1 --sleep-seconds 0 --progress

Expected:
- If pipeline approves, paper_observation_opened remains false until r60.14 learns to consume the bound candidate contract.
- next_step_allowed=R60_14_BOUND_CANDIDATE_CONSUMER_REQUIRED

Do not run direct r60.14.
