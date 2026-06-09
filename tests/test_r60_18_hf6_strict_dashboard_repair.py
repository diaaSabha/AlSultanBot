import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import virtual_paper_observation_runner_r60_18 as runner
from data import official_dashboard_r60_18 as dash
from tools.audit_r60_18_hf6_strict_dashboard_repair import run_audit


class R6018HF6StrictDashboardRepairTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_runner_strict_allocation_and_observation_disabled(self):
        self.assertTrue(runner.STRICT_ONLY_MODE)
        self.assertFalse(runner.OBSERVATION_MODE_ALLOWED)
        self.assertEqual(runner.STRICT_ALLOCATION_USD, 29.4)
        self.assertLess(runner.STRICT_RISK_HEAT_USD, 1.0)

    def test_runner_does_not_open_when_strict_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(runner, "RUNNER_STATE_PATH", root / "state.json"), \
                 mock.patch.object(runner, "LATEST_STATUS_PATH", root / "latest.json"), \
                 mock.patch.object(runner, "DASHBOARD_LATEST_PATH", root / "dash.json"), \
                 mock.patch.object(runner, "DAILY_REPORT_PATH", root / "daily.json"), \
                 mock.patch.object(runner, "SOURCE_OF_TRUTH_PATH", root / "source.json"), \
                 mock.patch.object(runner, "SESSION_LEDGER_PATH", root / "session.csv"), \
                 mock.patch.object(runner.PipelineRunner, "run", return_value={"strict_approved": False, "rejection_reasons": ["NO_ENTRY_APPROVED_AFTER_R60_4_R2"], "regime": "BULL"}):
                r = runner.StrictVirtualRunner(progress=False, allow_public_network=False, no_sleep=True)
                report = r.run_for_cycles(1)
                self.assertFalse(report["position_open"])
                self.assertEqual(report["observation_entry_count"], 0)
                self.assertTrue(report["strict_only_mode"])

    def test_dashboard_payload_has_strict_mode_and_gate_not_unknown(self):
        status = {
            "version": "x",
            "runner_status": "ACTIVE",
            "run_started_utc": dash.utc_now(),
            "position_open": False,
            "session_pnl_usd": 0,
            "strict_pipeline_check_count": 2,
            "strict_pipeline_approval_count": 0,
            "last_regime": "BULL",
            "last_rejection_reasons": "NO_ENTRY_APPROVED_AFTER_R60_4_R2",
        }
        signals = {"signals": [{"symbol": "BNBUSDT", "edge_type": "TREND_BULL_LONG", "signal_score": 9, "tier": "STRONG"}]}
        with mock.patch.object(dash, "latest_status", return_value=status), \
             mock.patch.object(dash, "read_json", side_effect=[{}, {}, {}, signals, {}]), \
             mock.patch.object(dash, "read_csv_rows", return_value=[]):
            payload = dash.build_payload()
            self.assertEqual(payload["system"]["mode"], "STRICT")
            self.assertIn("risk", payload)
            self.assertIn("exit_engine", payload)
            self.assertIn("calibration", payload)
            self.assertIn("governance", payload)
            self.assertIn(payload["entry_gate"]["symbols"]["BNBUSDT"]["gate_decision"], ["BLOCKED", "SIGNAL_ONLY", "APPROVED"])


if __name__ == "__main__":
    unittest.main()
