r49.1 — Public L2/OFI Liquidity Snapshot Builder

Install into project root, then run:

cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

python tools\audit_r49_1_public_l2_ofi_liquidity_snapshot_builder.py
python -m unittest tests.test_public_l2_ofi_liquidity_snapshot_builder_r49

Live public L2/OFI run using candidate symbols from r9-r1:

python -u -m data.public_l2_ofi_liquidity_snapshot_builder_r49 --overwrite-output --progress

Explicit symbols:

python -u -m data.public_l2_ofi_liquidity_snapshot_builder_r49 --symbols ADAUSDT,LINKUSDT --overwrite-output --progress

Offline public depth event replay for deterministic validation:

python -u -m data.public_l2_ofi_liquidity_snapshot_builder_r49 ^
  --source-symbol ADAUSDT ^
  --source-snapshot-json path\to\public_depth_snapshot.json ^
  --source-depth-events-jsonl path\to\public_depth_deltas.jsonl ^
  --overwrite-output --progress

Review outputs:

Get-Content memory\institutional_l2_ofi_review\r49_1_l2_ofi_liquidity_snapshot_report.json
Get-Content memory\institutional_l2_ofi_review\r49_l2_ofi_liquidity_snapshot.csv -TotalCount 30
Get-Content memory\institutional_l2_ofi_review\r49_1_l2_ofi_symbol_summary.csv
Get-Content memory\institutional_l2_ofi_review\r49_1_l2_ofi_feed_contract.csv
Get-Content memory\institutional_l2_ofi_review\r49_1_l2_ofi_contract_audit.csv

This step does not use private endpoints, signed requests, account endpoints, order endpoints, API keys, runtime publish, paper trading, or live trading.
