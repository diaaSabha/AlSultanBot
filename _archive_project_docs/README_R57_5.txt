r57.5 — LONG/SHORT Shadow Portfolio Observation
Version: 0.45.7.57-r57.5

Install from project root:
Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_5_LONG_SHORT_Shadow_Portfolio_Observation_Package.zip" -DestinationPath . -Force

Run:
python tools/audit_r57_5_long_short_shadow_portfolio_observation.py
python -m unittest tests.test_autoedge_long_short_shadow_portfolio_observation_r57_5
python -u -m data.autoedge_long_short_shadow_portfolio_observation_r57_5 --overwrite --progress
python -m unittest discover -s tests

Expected key fields:
r57_5_decision=
selected_candidate_id=
selected_mechanism=
shadow_portfolio_edge_count=
shadow_observation_count=
long_overlay_event_count=
short_only_net_r=
long_overlay_net_r=
hedged_net_r=
short_only_max_drawdown_r=
hedged_max_drawdown_r=
drawdown_reduction_percent=
net_r_preservation_percent=
shadow_observation_passed=
r57_5_passed=
blocker_summary=
