import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import r60_18_legacy_dashboard_data_bridge as mod
from tools.audit_r60_18_legacy_dashboard_data_bridge import run_audit


class R6018LegacyDashboardDataBridgeTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_payload_maps_r60_18_to_legacy_keys(self):
        status = {
            "runner_status": "ACTIVE",
            "last_regime": "EXTREME_BULL",
            "strict_pipeline_check_count": 5,
            "strict_pipeline_approval_count": 0,
            "observation_entry_count": 1,
            "position_open": True,
            "position_symbol": "BNBUSDT",
            "position_edge_type": "TREND_BULL_LONG",
            "position_entry_mode": "OBSERVATION_STRICT_BLOCKED_ATTRIBUTION",
            "position_hwm_pnl_usd": 1.0,
            "position_lwm_pnl_usd": -3.0,
            "last_rejection_reasons": "NO_ENTRY_APPROVED_AFTER_R60_4_R2|R60_7_R1_DRY_CYCLE_NOT_PASSED",
            "session_pnl_usd": 0.0,
            "session_return_percent": 0.0,
        }
        with mock.patch.object(mod, "latest_status", return_value=status), \
             mock.patch.object(mod, "read_csv_rows", return_value=[]), \
             mock.patch.object(mod, "market_snapshot_metrics", return_value={
                 "btc_24h_percent": 3.1,
                 "breadth_u_d": "4/0",
                 "breadth_up_down_flat": "4/0/0",
                 "vol_proxy_percent": 2.2,
                 "symbol_count": 4,
             }):
            payload = mod.build_legacy_payload()
            self.assertEqual(payload["active_regime"], "EXTREME_BULL")
            self.assertEqual(payload["open_observation_count"], 1)
            self.assertEqual(payload["position_symbol"], "BNBUSDT")
            self.assertEqual(payload["observation_entry_count"], 1)
            self.assertEqual(payload["blocked_edges"], 2)
            self.assertFalse(payload["real_order_submitted"])
            self.assertFalse(payload["live_trading"])

    def test_discovers_fetch_targets_from_legacy_html(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            html = root / "dashboard" / "index.html"
            html.parent.mkdir(parents=True)
            html.write_text("""
            <h1>Legacy Public-Paper Dashboard</h1>
            <script>
            fetch('latest_runtime_status.json?ts=' + Date.now())
            fetch("regime_evidence_latest.json")
            </script>
            """, encoding="utf-8")
            targets = mod.discover_json_targets(root)
            text_targets = [str(x).replace("\\\\", "/") for x in targets]
            self.assertTrue(any("latest_runtime_status.json" in x for x in text_targets))
            self.assertTrue(any("regime_evidence_latest.json" in x for x in text_targets))

    def test_sync_once_writes_target(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "legacy" / "latest_runtime_status.json"
            with mock.patch.object(mod, "build_legacy_payload", return_value={"paper_only": True, "position_symbol": "BNBUSDT", "real_order_submitted": False, "live_trading": False}), \
                 mock.patch.object(mod, "BRIDGE_PAYLOAD", root / "payload.json"), \
                 mock.patch.object(mod, "BRIDGE_STATUS", root / "bridge_status.json"):
                report = mod.sync_once(project_root=root, targets=[target])
                self.assertEqual(report["target_count"], 1)
                self.assertTrue(target.exists())
                self.assertIn("BNBUSDT", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
