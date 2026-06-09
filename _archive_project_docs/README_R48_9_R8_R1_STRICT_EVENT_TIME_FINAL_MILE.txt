r48.9-r8-r1 — Strict Institutional Event-Time Information Bars + Final Mile Contracts
Version: 0.45.7.48-r48.9-r8-r1

Copy the package into the project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run:

python tools\audit_r48_9_r8_institutional_event_time_bars.py
python -m unittest tests.test_institutional_event_time_bars_r48
python -u -m data.institutional_event_time_bars_r48_rebuild --overwrite-output --progress

Optional strict local trade CSV run:

python -u -m data.institutional_event_time_bars_r48_rebuild --source-trades sample_trades.csv --overwrite-output --progress

Optional final-mile review-only inputs:

python -u -m data.institutional_event_time_bars_r48_rebuild ^
  --source-trades sample_trades.csv ^
  --source-l2 sample_l2_quotes.csv ^
  --source-executions sample_execution_fills.csv ^
  --source-exposures sample_portfolio_exposures.csv ^
  --overwrite-output --progress

Read outputs:

Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_event_time_strict_report.json
Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_information_bar_summary.csv
Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_imbalance_bar_diagnostics.csv -TotalCount 20
Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_fractional_diff_diagnostics.csv -TotalCount 20
Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_l2_ofi_review.csv -TotalCount 20
Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_adaptive_tca_review.csv -TotalCount 20
Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_beta_hedge_review.csv -TotalCount 20
Get-Content memory\institutional_event_time_information_bars_strict\r48_9_r8_r1_xai_shapley_review.jsonl -TotalCount 20

This step must remain: no replay, no runtime publish, no orders, no paper start, no parameter tuning.
