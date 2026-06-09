# Mega Step r46.0 — Install and Run

```powershell
python tools\audit_step_r46_0_edge_exit_shadow_replay_eligibility.py
python -m unittest tests.test_edge_exit_candidate_hardening_shadow_replay_eligibility -v
python -u -m data.edge_exit_candidate_hardening_shadow_replay_eligibility --overwrite-output --progress
python -m unittest discover -s tests
```

Optional offline proof:

```powershell
python -u -m data.edge_exit_candidate_hardening_shadow_replay_eligibility --overwrite-output --progress --no-public-network
```
