# r60.18-HF3 — Force Bridge to Existing Legacy r58/r59 Dashboard

The screenshot still shows old r59/r58 values. That means the old dashboard is reading the old r58/r59 JSON path, not the r60.18 JSON.

This patch force-writes r60.18 values into these legacy paths:
memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json
memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/regime_evidence_latest.json
memory/auto_edge_discovery_engine_r56/r59_0_dashboard_latest/latest_runtime_status.json
memory/auto_edge_discovery_engine_r56/r59_0_dashboard_latest/regime_evidence_latest.json
and a few aliases.

Commands:
python tools/audit_r60_18_force_legacy_r58_dashboard_bridge.py
python -m unittest tests.test_r60_18_force_legacy_r58_dashboard_bridge

Run once:
python -u -m data.r60_18_force_legacy_r58_dashboard_bridge --once --progress

Run live bridge:
python -u -m data.r60_18_force_legacy_r58_dashboard_bridge --watch --interval 3 --progress

Keep r60.18 running separately:
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24

Then hard-refresh the existing old dashboard page: Ctrl+F5.
