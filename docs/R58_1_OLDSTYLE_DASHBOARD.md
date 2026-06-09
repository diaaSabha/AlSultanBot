r58.1 Old-Style Read-Only Dashboard

This package adds a local dashboard that copies the old r56/r57 card-and-table layout and reads r58.1 realtime TTL5 output files.

Start:
  powershell -ExecutionPolicy Bypass -File tools\start_r58_1_oldstyle_dashboard.ps1

URL:
  http://127.0.0.1:8186

It is read-only: no market fetches, no runtime control, no payload writes, no order requests.
