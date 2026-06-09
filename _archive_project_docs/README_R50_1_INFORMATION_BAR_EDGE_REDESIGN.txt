r50.1 — Institutional Information-Bar Edge Redesign

Copy files into project root, then run:

cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

python -m unittest tests.test_information_bar_edge_redesign_r50_1
python tools\audit_r50_1_information_bar_edge_redesign.py
python -u -m data.information_bar_edge_redesign_r50_1 --overwrite-output --progress

Then inspect:

Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_information_bar_edge_redesign_report.json
Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_console_surgical_summary.txt
Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_candidate_redesign_survival_summary.csv
Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_redesigned_alpha_replay_trades.csv -TotalCount 80
Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_alpha_gate_decisions.csv -TotalCount 80
Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_source_status.csv
Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_integrity_audit.csv
Get-Content memory\information_bar_edge_redesign_r50_1\r50_1_feature_confirmation_audit.csv

This step does not create orders, does not start paper trading, and does not publish runtime parameters.
