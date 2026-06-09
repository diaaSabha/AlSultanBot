AlSultanBot Mega Step r48.9 — Operator-Approved Pre-Paper Profitability Replay Gate

Install by extracting this ZIP over the project root with Replace files enabled.

Run:

python tools/audit_r48_9_pre_paper_profitability_replay_gate.py
python -m unittest tests.test_pre_paper_profitability_replay_gate
python -u -m data.pre_paper_profitability_replay_gate_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

Expected behavior:
- If r48.8-r3 approval is missing, the step is HELD.
- If public OHLCV data is missing, the step is HELD.
- If fewer than 100 closed replay trades are produced, the step is HELD_INSUFFICIENT_SAMPLE.
- If enough trades exist but profitability gates fail, the step is FAILED_REMEDIATION_REQUIRED.
- Only if all gates pass does it allow the next controlled paper pilot start package review.

This step never starts paper trading and never creates orders.
