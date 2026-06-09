AlSultanBot r48.9-r8 — Institutional Event-Time Information Bar Engine + Timeframe Contract Rebuild
Version: 0.45.7.48-r48.9-r8

Install by copying these folders into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Files:
- research/institutional_event_time_bars.py
- data/institutional_event_time_bars_r48_rebuild.py
- tests/test_institutional_event_time_bars_r48.py
- tools/audit_r48_9_r8_institutional_event_time_bars.py
- docs/R48_9_R8_INSTITUTIONAL_EVENT_TIME_BARS_TIMEFRAME_REBUILD.md

Run:
python tools\audit_r48_9_r8_institutional_event_time_bars.py
python -m unittest tests.test_institutional_event_time_bars_r48
python -u -m data.institutional_event_time_bars_r48_rebuild --overwrite-output --progress

Optional offline run after source trades exist:
python -u -m data.institutional_event_time_bars_r48_rebuild --source-trades memory\institutional_event_time_information_bars\r48_9_r8_source_public_agg_trades.csv --overwrite-output --progress

Read:
Get-Content memory\institutional_event_time_information_bars\r48_9_r8_event_time_bar_rebuild_report.json
Get-Content memory\institutional_event_time_information_bars\r48_9_r8_information_bar_summary.csv
Get-Content memory\institutional_event_time_information_bars\r48_9_r8_information_bars.csv -TotalCount 20
Get-Content memory\institutional_event_time_information_bars\r48_9_r8_fractional_diff_features.csv -TotalCount 20

Safety:
No replay, no runtime publish, no paper start, no orders, no private endpoints, no signed requests.
