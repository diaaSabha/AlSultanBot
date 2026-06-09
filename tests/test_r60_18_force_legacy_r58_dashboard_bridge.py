import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import r60_18_force_legacy_r58_dashboard_bridge as mod
from tools.audit_r60_18_force_legacy_r58_dashboard_bridge import run_audit


def _norm(path):
    return str(path).replace("\\", "/")


class R6018ForceLegacyR58DashboardBridgeTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_forced_targets_include_old_r58_path(self):
        targets = [_norm(x) for x in mod.forced_targets()]
        self.assertTrue(any("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json" in x for x in targets))
        self.assertTrue(any("regime_evidence_latest.json" in x for x in targets))

    def test_payload_maps_r60_18_status_to_old_cards(self):
        status = {
            "runner_status": "ACTIVE",
            "last_regime": "EXTREME_BULL",
            "strict_pipeline_check_count": 1,
            "strict_pipeline_approval_count": 0,
            "observation_entry_count": 1,
            "position_open": True,
            "position_symbol": "BNBUSDT",
            "position_edge_type": "TREND_BULL_LONG",
            "position_entry_mode": "OBSERVATION_STRICT_BLOCKED_ATTRIBUTION",
            "position_hwm_pnl_usd": 0.0,
            "position_lwm_pnl_usd": -3.664,
            "last_rejection_reasons": "NO_ENTRY_APPROVED_AFTER_R60_4_R2|R60_7_R1_DRY_CYCLE_NOT_PASSED",
        }
        with mock.patch.object(mod, "latest_status", return_value=status), \
             mock.patch.object(mod, "read_csv_rows", return_value=[]), \
             mock.patch.object(mod, "market_snapshot_metrics", return_value={
                 "btc_24h_percent": 3.1,
                 "eth_24h_percent": 2.2,
                 "sol_24h_percent": 4.1,
                 "breadth_u_d": "4/0",
                 "breadth_up_down_flat": "4/0/0",
                 "vol_proxy_percent": 2.2,
                 "symbol_count": 4,
             }):
            payload = mod.build_legacy_payload()
            self.assertEqual(payload["active_regime"], "EXTREME_BULL")
            self.assertEqual(payload["open_observation_count"], 1)
            self.assertEqual(payload["position_symbol"], "BNBUSDT")
            self.assertEqual(payload["position_entry_mode"], "OBSERVATION_STRICT_BLOCKED_ATTRIBUTION")
            self.assertFalse(payload["real_order_submitted"])
            self.assertFalse(payload["live_trading"])

    def test_sync_once_writes_forced_target(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "memory" / "auto_edge_discovery_engine_r56" / "r58_1_dashboard_latest" / "latest_runtime_status.json"
            with mock.patch.object(mod, "build_legacy_payload", return_value={"position_symbol": "BNBUSDT", "active_regime": "EXTREME_BULL", "real_order_submitted": False, "live_trading": False}), \
                 mock.patch.object(mod, "BRIDGE_PAYLOAD", root / "payload.json"), \
                 mock.patch.object(mod, "BRIDGE_STATUS", root / "bridge_status.json"):
                report = mod.sync_once(targets=[target])
                self.assertEqual(report["target_count"], 1)
                self.assertTrue(target.exists())
                self.assertIn("BNBUSDT", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
