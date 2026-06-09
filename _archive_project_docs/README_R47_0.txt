Mega Step r47.0 — Candidate Shadow Replay Validation
version=0.45.7.47-r47.0

Copy/extract this ZIP into the project root, preserving folders.

Run in Windows PowerShell:

python tools/audit_r47_0_candidate_shadow_replay_validation.py
python -m unittest tests.test_candidate_shadow_replay_validation
python -u -m data.candidate_shadow_replay_validation --overwrite-output --progress
python -m unittest discover -s tests

Boundaries:
Paper Runtime Only
Public Live Data Evidence Preferred
No Real Credentials
No API Key Activation
No Private Endpoints
No Signed Requests
No Orders
No Live Trading
Risk Engine Final Authority
No runtime activation
