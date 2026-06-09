import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import virtual_paper_observation_runner_r60_18 as runner
from data import official_dashboard_r60_18 as dash
from tools.audit_r60_18_hf7_clean_strict_restart import run_audit


class R6018HF7CleanStrictRestartTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_constants_are_strict_and_small_allocation(self):
        self.assertTrue(runner.STRICT_ONLY_MODE)
        self.assertFalse(runner.OBSERVATION_MODE_ALLOWED)
        self.assertEqual(runner.DEFAULT_ALLOCATION_USD, 29.4)
        self.assertLess(runner.risk_heat_from_allocation(29.4), 1.0)

    def test_clean_reset_archives_ledgers_and_state(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "state.json"
            trade = root / "trade.csv"
            state.write_text("{}", encoding="utf-8")
            trade.write_text("bad", encoding="utf-8")
            with mock.patch.object(runner, "R60_ROOT", root), \
                 mock.patch.object(runner, "STATE_PATH", state), \
                 mock.patch.object(runner, "TRADE_LEDGER_PATH", trade), \
                 mock.patch.object(runner, "LATEST_STATUS_PATH", root / "latest.json"), \
                 mock.patch.object(runner, "DASHBOARD_STATUS_PATH", root / "dash.json"), \
                 mock.patch.object(runner, "SESSION_LEDGER_PATH", root / "session.csv"), \
                 mock.patch.object(runner, "ATTRIBUTION_LEDGER_PATH", root / "attr.csv"), \
                 mock.patch.object(runner, "DAILY_REPORT_PATH", root / "daily.json"), \
                 mock.patch.object(runner, "SOURCE_OF_TRUTH_PATH", root / "source.json"), \
                 mock.patch.object(runner, "RESET_REPORT_PATH", root / "reset.json"):
                report = runner.archive_and_clean_state()
                self.assertFalse(state.exists())
                self.assertFalse(trade.exists())
                self.assertEqual(report["reset_status"], "R60_18_HF7_CLEAN_RESET_COMPLETED")

    def test_runner_does_not_open_when_strict_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(runner, "STATE_PATH", root / "state.json"), \
                 mock.patch.object(runner, "LATEST_STATUS_PATH", root / "latest.json"), \
                 mock.patch.object(runner, "DASHBOARD_STATUS_PATH", root / "dash.json"), \
                 mock.patch.object(runner, "DAILY_REPORT_PATH", root / "daily.json"), \
                 mock.patch.object(runner, "SOURCE_OF_TRUTH_PATH", root / "source.json"), \
                 mock.patch.object(runner, "SESSION_LEDGER_PATH", root / "session.csv"), \
                 mock.patch.object(runner.PipelineRunner, "run", return_value={"strict_approved": False, "rejection_reasons": ["NO_ENTRY_APPROVED_AFTER_R60_4_R2"], "regime": "BULL"}):
                r = runner.StrictRunner(allocation_usd=29.4, progress=False, allow_public_network=False, no_sleep=True, run_hours=1)
                report = r.run_for_cycles(1)
                self.assertFalse(report["position_open"])
                self.assertEqual(report["position_allocation_usd"], None)
                self.assertEqual(report["observation_entry_count"], 0)

    def test_dashboard_gate_decision_not_unknown(self):
        self.assertEqual(dash.gate_decision_from({"hard_blocks": ["X"]}), "ENTRY_BLOCKED_REVIEW_ONLY")
        self.assertEqual(dash.gate_decision_from({"approved": True}), "APPROVED")
        self.assertEqual(dash.gate_decision_from({}), "SIGNAL_ONLY")


if __name__ == "__main__":
    unittest.main()
