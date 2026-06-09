# AlSultanBot r51.1 Patch

Adds Mega Step r51.1: Edge Evidence Post-Replay Triage + Gate Repair Diagnostic.

This step reads r51.0 outputs and determines whether the blocker is still sample insufficiency or whether the replay sample is sufficient and the strategy itself failed to prove edge.

Run from project root:

```powershell
python tools/audit_r51_1_edge_evidence_post_replay_triage.py
python -m unittest tests.test_edge_evidence_post_replay_triage_r51_1
python -u -m data.edge_evidence_post_replay_triage_r51_1 --overwrite-output --progress
```
