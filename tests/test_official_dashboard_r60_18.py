import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import official_dashboard_r60_18 as mod
from tools.audit_official_dashboard_r60_18 import run_audit


class OfficialDashboardR6018HF5Tests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_build_payload_has_required_sections(self):
        status = {
            "version": "0.45.7.60-r60.18",
            "runner_status": "ACTIVE",
            "run_started_utc": mod.utc_now(),
            "position_open": True,
            "position_symbol": "BNBUSDT",
            "position_edge_type": "TREND_BULL_LONG",
            "position_direction": "LONG",
            "position_entry_price": 609.01,
            "position_allocation_usd": 892.5,
            "position_risk_heat_usd": 6.44322,
            "position_entry_mode": "OBSERVATION_STRICT_BLOCKED_ATTRIBUTION",
            "session_pnl_usd": 0.0,
            "session_return_percent": 0.0,
            "strict_pipeline_check_count": 1,
            "strict_pipeline_approval_count": 0,
            "last_regime": "EXTREME_BULL",
            "paper_only": True,
            "real_order_submitted": False,
            "live_trading": False,
        }
        with mock.patch.object(mod, "latest_status", return_value=status), \
             mock.patch.object(mod, "read_json", return_value={}), \
             mock.patch.object(mod, "read_csv_rows", return_value=[]):
            payload = mod.build_payload()
            for key in ["system","position","session","market","entry_gate","exit_engine","risk","recent_trades","calibration","governance"]:
                self.assertIn(key, payload)
            self.assertEqual(payload["position"]["symbol"], "BNBUSDT")
            self.assertFalse(payload["governance"]["live_trading"])
            self.assertTrue(payload["governance"]["paper_only"])

    def test_install_writes_official_html_and_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(mod, "OFFICIAL_DIR", root / "memory" / "official_dashboard"), \
                 mock.patch.object(mod, "OFFICIAL_HTML", root / "memory" / "official_dashboard" / "index.html"), \
                 mock.patch.object(mod, "OFFICIAL_STATUS", root / "memory" / "official_dashboard" / "latest_runtime_status.json"), \
                 mock.patch.object(mod, "OFFICIAL_POINTER", root / "memory" / "institutional_runner_v2" / "OFFICIAL_DASHBOARD_PATH.json"), \
                 mock.patch.object(mod, "build_payload", return_value={"system": {"runner_status": "ACTIVE"}, "governance": {"live_trading": False}}):
                report = mod.install_dashboard()
                html = (root / "memory" / "official_dashboard" / "index.html").read_text(encoding="utf-8")
                self.assertIn("Official Al Sultan Trading Dashboard", html)
                self.assertIn("latest_runtime_status.json", html)
                self.assertTrue((root / "memory" / "official_dashboard" / "latest_runtime_status.json").exists())
                self.assertIn("official_dashboard_url", report)


if __name__ == "__main__":
    unittest.main()
