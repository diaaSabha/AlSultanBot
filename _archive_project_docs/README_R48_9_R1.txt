
AlSultanBot Mega Step r48.9-r1
Live Public Pre-Paper Profitability Replay Gate

Install:
  Extract this ZIP over the project root with Replace files.

Run:
  python tools/audit_r48_9_r1_live_public_pre_paper_profitability_replay_gate.py
  python -m unittest tests.test_live_public_pre_paper_profitability_replay_gate
  python -u -m data.live_public_pre_paper_profitability_replay_gate_r48_smoke --overwrite-output --progress
  python tools/audit_clean_full_project.py
  python -m unittest discover -s tests

Expected pass marker if profitable:
  replay_gate_passed=True
  next_controlled_paper_pilot_start_package_allowed=True
  blocker_summary=[]

If it fails, do not start paper pilot. Repair the exact blocker first.
