import json
import tempfile
import unittest
from pathlib import Path

from research.pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack import (
    run_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack,
    run_default_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack,
)
from tools.audit_step_r17_0_pre_live_blocker_matrix import run_audit

class PreLiveBlockerMatrixPaperToLiveGapAuditMegaPackTests(unittest.TestCase):
    def _source(self, root):
        path = Path(root) / "src"
        path.mkdir()
        (path / "multi_session_paper_runtime_hardening_mega_pack_report.json").write_text(json.dumps({
            "multi_session_paper_runtime_decision": "MULTI_SESSION_5_POSITION_PAPER_RUNTIME_HARDENED_READY_FOR_PRE_LIVE_BLOCKER_MATRIX_REVIEW",
            "multi_session_paper_runtime_hardening_passed": True,
        }), encoding="utf-8")
        return path

    def test_pre_live_review_passes_with_r16_0_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack(self._source(tmp), Path(tmp) / "out", True)
            self.assertTrue(report["pre_live_review_passed"], report)
            self.assertEqual(report["version"], "0.45.7.05-r17.0")
            self.assertTrue(report["live_activation_blocked"])
            self.assertEqual(report["boundary_pass_percent"], 100.0)
            self.assertEqual(report["minimum_paper_evidence_pass_percent"], 100.0)
            self.assertTrue(report["paper_to_live_gap_audit_created"])
            self.assertTrue(report["pre_live_blocker_matrix_created"])
            self.assertTrue(report["final_no_live_activation_freeze_created"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack(Path(tmp) / "missing", Path(tmp) / "out", True)
            self.assertFalse(report["pre_live_review_passed"])
            self.assertIn("SOURCE_R16_0_MULTI_SESSION_REPORT_MISSING", report["blocker_summary"])

    def test_no_live_activation_no_real_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack(self._source(tmp), Path(tmp) / "out", True)
            self.assertTrue(report["pre_live_review_only"])
            self.assertTrue(report["paper_to_live_gap_audit_only"])
            self.assertFalse(report["live_activation_allowed_now"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["network_used"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack))

if __name__ == "__main__":
    unittest.main()
