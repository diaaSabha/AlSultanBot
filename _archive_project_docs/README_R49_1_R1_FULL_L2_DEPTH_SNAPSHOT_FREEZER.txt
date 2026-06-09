r49.1-r1 — Full L2 Depth Snapshot Freezer

Purpose:
Create the missing strict full-L2 artifact required by r49.4-r1:

  memory\institutional_l2_ofi_review\r49_l2_full_depth_snapshot.jsonl

Install by extracting this package into:

  C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Commands:

  cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

  python tools\audit_r49_1_r1_full_l2_depth_snapshot_freezer.py

  python -m unittest tests.test_full_l2_depth_snapshot_freezer_r49_r1

  python -u -m data.full_l2_depth_snapshot_freezer_r49_r1 --overwrite-output --progress

Optional explicit symbols:

  python -u -m data.full_l2_depth_snapshot_freezer_r49_r1 --symbols ADAUSDT,LINKUSDT --overwrite-output --progress

After running, send:

  Get-Content memory\institutional_l2_ofi_review\r49_1_r1_full_l2_depth_snapshot_report.json
  Get-Content memory\institutional_l2_ofi_review\r49_l2_full_depth_snapshot.jsonl -TotalCount 5
  Get-Content memory\institutional_l2_ofi_review\r49_1_r1_full_l2_depth_snapshot_summary.csv
  Get-Content memory\institutional_l2_ofi_review\r49_1_r1_l2_depth_vwap_slippage_predictions.csv -TotalCount 30
  Get-Content memory\institutional_l2_ofi_review\r49_1_r1_full_l2_depth_source_status.csv
  Get-Content memory\institutional_l2_ofi_review\r49_1_r1_full_l2_depth_contract_audit.csv

Review-only boundaries:
No private endpoints, no signed requests, no account endpoint, no order endpoint, no API keys, no orders, no paper start, no live trading, no runtime publish.


Hotfix note: fixture/offline runs with no explicit symbols are now isolated from project memory; missing fixture-local candidate source blocks correctly.
