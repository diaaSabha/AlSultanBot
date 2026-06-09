# AlSultanBot r60.14 Patch Bundle

Step:
r60.14 — 1H Live Public Paper Observation Data Collection
Using r60.13-r2 Exit Engine Baseline
Paper Observation Only / Public Data Only / No Real Credentials / No Private Endpoints / No Signed Requests / No Orders / No Live Trading

Files:
- data/live_public_paper_observation_data_collection_r60_14.py
- tests/test_live_public_paper_observation_data_collection_r60_14.py
- tools/audit_r60_14_live_public_paper_observation_data_collection.py

PowerShell install:
Copy the folders into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Commands:
python tools/audit_r60_14_live_public_paper_observation_data_collection.py
python -m unittest tests.test_live_public_paper_observation_data_collection_r60_14
python -u -m data.live_public_paper_observation_data_collection_r60_14 --cycles 3 --sleep-seconds 0 --progress
python -u -m data.live_public_paper_observation_data_collection_r60_14 --cycles 60 --sleep-seconds 60 --progress
python -m unittest discover -s tests

Outputs:
- memory/institutional_runner_v2/r60_14_latest_runtime_status.json
- memory/institutional_runner_v2/r60_14_source_of_truth.json
- memory/institutional_runner_v2/r60_14_position_state_latest.json
- memory/institutional_runner_v2/r60_14_exit_decision_ledger.csv
- memory/institutional_runner_v2/r60_14_closed_observations.csv
- memory/institutional_runner_v2/r60_14_exit_engine_baseline_config.json
- memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json
