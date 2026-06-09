import json
import tempfile
import unittest
from pathlib import Path

from research.multi_session_paper_runtime_hardening_mega_pack import (
    run_multi_session_paper_runtime_hardening_mega_pack,
    run_default_multi_session_paper_runtime_hardening_mega_pack,
)
from tools.audit_step_r16_0_multi_session_paper_runtime_hardening import run_audit

class MultiSessionPaperRuntimeHardeningMegaPackTests(unittest.TestCase):
    def _source(self, root):
        p = Path(root) / "src"
        p.mkdir()
        (p / "controlled_5_position_paper_pilot_mega_pack_report.json").write_text(json.dumps({
            "controlled_5_position_paper_pilot_decision": "CONTROLLED_5_POSITION_PAPER_PILOT_READY_FOR_MULTI_SESSION_RUNTIME_HARDENING_REVIEW",
            "controlled_5_position_paper_pilot_passed": True,
        }), encoding="utf-8")
        return p

    def test_multi_session_runtime_passes_with_r15_0_source(self):
        with tempfile.TemporaryDirectory() as td:
            report = run_multi_session_paper_runtime_hardening_mega_pack(self._source(td), Path(td) / "out", True)
            self.assertTrue(report["multi_session_paper_runtime_hardening_passed"], report)
            self.assertEqual(report["version"], "0.45.7.04-r16.0")
            self.assertEqual(report["session_count"], 4)
            self.assertEqual(report["total_cycle_count"], 28)
            self.assertEqual(report["paper_position_cap"], 5)
            self.assertEqual(report["session_pass_percent"], 100.0)
            self.assertEqual(report["kill_switch_drill_pass_percent"], 100.0)
            self.assertEqual(report["rollback_drill_pass_percent"], 100.0)
            self.assertEqual(report["persistence_readback_pass_percent"], 100.0)
            self.assertTrue(report["next_pre_live_blocker_matrix_review_allowed"])
            self.assertFalse(report["next_real_order_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as td:
            report = run_multi_session_paper_runtime_hardening_mega_pack(Path(td) / "missing", Path(td) / "out", True)
            self.assertFalse(report["multi_session_paper_runtime_hardening_passed"])
            self.assertIn("SOURCE_R15_0_5_POSITION_REPORT_MISSING", report["blocker_summary"])

    def test_no_real_orders_no_external_submit(self):
        with tempfile.TemporaryDirectory() as td:
            report = run_multi_session_paper_runtime_hardening_mega_pack(self._source(td), Path(td) / "out", True)
            self.assertTrue(report["paper_only"])
            self.assertTrue(report["local_runtime_only"])
            self.assertTrue(report["kill_switch_drill_executed_local_only"])
            self.assertTrue(report["rollback_drill_executed_local_only"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["paper_close_external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["network_used"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_multi_session_paper_runtime_hardening_mega_pack))

if __name__ == "__main__":
    unittest.main()
