AlSultanBot r57.0 — AutoEdge LONG Counter-Edge Discovery
Version: 0.45.7.57-r57.0

Install:
  Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_0_AutoEdge_LONG_CounterEdge_Discovery_Package.zip" -DestinationPath . -Force

Run:
  python tools/audit_r57_0_autoedge_long_counter_edge_discovery.py
  python -m unittest tests.test_autoedge_long_counter_edge_discovery_r57_0
  python -u -m data.autoedge_long_counter_edge_discovery_r57_0 --overwrite --progress
  python -m unittest discover -s tests

Research-only constraints:
  No orders
  No live trading
  No runtime activation
  No private endpoints
  No signed requests
  No API key
  No change to existing SHORT edges

Main output:
  memory\auto_edge_discovery_engine_r56\r57_0_autoedge_long_counter_edge_discovery_report.json
