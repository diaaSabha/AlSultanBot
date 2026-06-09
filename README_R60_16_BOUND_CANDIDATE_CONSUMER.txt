# r60.16 — Bound Candidate Paper Observation Consumer

Purpose:
- r60.15 selects and approves a candidate, then writes:
  memory/institutional_runner_v2/r60_15_bound_candidate_contract_latest.json
- r60.16 consumes that exact contract and opens/monitors paper observation only for the exact candidate.
- It does not use r60.14 default symbol selection.

Safety:
- Public Binance only: /api/v3/ticker/price and /api/v3/klines.
- No API key.
- No private endpoints.
- No signed requests.
- No order endpoints.
- No paper order request.
- No real order.
- No live trading.

Run:
python tools/audit_r60_16_bound_candidate_consumer.py
python -m unittest tests.test_bound_candidate_paper_observation_consumer_r60_16

Then create a fresh candidate contract:
python -u -m data.live_public_paper_observation_pipeline_bound_r60_15 --cycles 1 --sleep-seconds 0 --progress

If r60.15 creates a bound contract:
python -u -m data.bound_candidate_paper_observation_consumer_r60_16 --cycles 1 --sleep-seconds 0 --allow-public-network --progress --overwrite

Do not run direct r60.14.
