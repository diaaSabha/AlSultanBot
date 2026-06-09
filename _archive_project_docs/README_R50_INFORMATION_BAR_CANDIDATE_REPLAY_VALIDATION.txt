AlSultanBot Mega Step r50.0 — Institutional Event-Driven Information-Bar Candidate Replay Validation
5 Candidates Only / OESM Mock / TCA EMA Slippage / Cost Drag Survival / No Tuning / No Runtime / No Orders / No Paper Start

COPY INTO PROJECT ROOT:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

FILES:
- research\information_bar_candidate_replay_validation_r50.py
- data\information_bar_candidate_replay_validation_r50.py
- tests\test_information_bar_candidate_replay_validation_r50.py
- tools\audit_r50_information_bar_candidate_replay.py
- docs\R50_INFORMATION_BAR_CANDIDATE_REPLAY_VALIDATION.md

COMMANDS:
cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

python tools\audit_r50_information_bar_candidate_replay.py
python -m unittest tests.test_information_bar_candidate_replay_validation_r50
python -u -m data.information_bar_candidate_replay_validation_r50 --overwrite-output --progress

READ OUTPUTS:
Get-Content memory\information_bar_candidate_replay_validation_r50\r50_information_bar_candidate_replay_report.json
Get-Content memory\information_bar_candidate_replay_validation_r50\r50_console_surgical_summary.txt
Get-Content memory\information_bar_candidate_replay_validation_r50\r50_candidate_survival_summary.csv
Get-Content memory\information_bar_candidate_replay_validation_r50\r50_candidate_replay_trades.csv -TotalCount 80
Get-Content memory\information_bar_candidate_replay_validation_r50\r50_replay_source_status.csv
Get-Content memory\information_bar_candidate_replay_validation_r50\r50_replay_integrity_audit.csv

EXPECTED:
- PASS only if at least one of the five frozen candidates survives post-cost replay and cost_drag_percent < 20%.
- FAIL if candidates are killed by friction, marginal after cost drag, or have no directional edge.
- No grid search, no threshold tuning, no runtime publish, no orders, no paper start.


Hotfix r1: preserves strict five-candidate scope while accepting both full institutional information-bar names (dollar_imbalance/volume_imbalance/tick_imbalance) and legacy short aliases (dollar/volume/tick) in the event-bar source file. No tuning, runtime, order, or paper-start logic changed.


Hotfix r50.0-r3: adds source lineage resolver. It prioritizes r48_9_r8_r1_information_bars.csv but, if that configured source does not contain the frozen r48.9-r9 candidate pairs, it selects r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv and discloses the fallback in the report/source status. No tuning, no order, no runtime changes.
