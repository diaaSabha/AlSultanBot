AlSultanBot Mega Step r48.9-r10-r1 — Information-Bar Candidate Replay Validation
5 Candidates Only / Post-Cost / No Tuning / No Runtime / No Orders / No Paper Start

INSTALL / COPY
Copy these folders into the project root:
- research
- data
- tests
- tools
- docs

COMMANDS
cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

python tools\audit_r48_9_r10_information_bar_candidate_replay.py
python -m unittest tests.test_information_bar_candidate_replay_validation_r48
python -u -m data.information_bar_candidate_replay_validation_r48 --overwrite-output --progress

OUTPUTS
Get-Content memory\information_bar_candidate_replay_validation\r48_9_r10_information_bar_candidate_replay_report.json
Get-Content memory\information_bar_candidate_replay_validation\r48_9_r10_candidate_replay_summary.csv
Get-Content memory\information_bar_candidate_replay_validation\r48_9_r10_candidate_replay_trades.csv -TotalCount 50
Get-Content memory\information_bar_candidate_replay_validation\r48_9_r10_candidate_scope_contract.csv
Get-Content memory\information_bar_candidate_replay_validation\r48_9_r10_replay_integrity_audit.csv

EXPECTED BEHAVIOR
- PASS only if at least one of the five r9-r1 candidates proves post-cost replay edge.
- FAIL if no candidate beats its post-cost break-even, profit factor, expectancy, and drawdown gates.
- FAIL if candidate scope is expanded or if tuning/runtime/order flags are present.

BOUNDARIES
No private endpoints.
No signed requests.
No order endpoints.
No orders.
No paper start.
No live trading.
No runtime publish.
No parameter tuning.
No XGBoost retraining.
No symbol filtering change.


Hotfix r1: narrows numeric risk-geometry source validation to replayable warmup-complete candidate rows only; non-candidate/non-warmup ATR warmup gaps no longer block replay integrity. No parameter tuning, no entry/exit logic change.
