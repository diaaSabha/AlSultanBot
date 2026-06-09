# r60.14-review — Open Observation Staleness + Exit Non-Closure Diagnostic

Purpose:
- Stop blind long-cycle collection when r60.14 already shows 60 cycles with zero closed observations and an open losing observation.
- Diagnostic only.
- No parameter changes.
- No strategy changes.
- No orders.
- No live trading.

Run:
python tools/audit_r60_14_open_observation_staleness_review.py
python -m unittest tests.test_live_public_paper_observation_staleness_review_r60_14
python -u -m data.live_public_paper_observation_staleness_review_r60_14 --overwrite --progress
python -m unittest discover -s tests
