import json, tempfile, unittest
from pathlib import Path
from research.controlled_5_position_paper_pilot_mega_pack import run_controlled_5_position_paper_pilot_mega_pack, run_default_controlled_5_position_paper_pilot_mega_pack
from tools.audit_step_r15_0_controlled_5_position_paper_pilot import run_audit

class Controlled5PositionPaperPilotMegaPackTests(unittest.TestCase):
    def _source(self, root):
        p=Path(root)/"src"; p.mkdir()
        (p/"extended_paper_pilot_scaling_mega_pack_report.json").write_text(json.dumps({"extended_paper_pilot_scaling_decision":"EXTENDED_PAPER_PILOT_14_CYCLE_OBSERVATION_READY_FOR_5_POSITION_PAPER_PILOT_REVIEW","next_5_position_paper_pilot_review_allowed":True}), encoding="utf-8")
        return p
    def test_5_position_pilot_passes_with_r14_9_source(self):
        with tempfile.TemporaryDirectory() as td:
            r=run_controlled_5_position_paper_pilot_mega_pack(self._source(td), Path(td)/"out", True)
            self.assertTrue(r["controlled_5_position_paper_pilot_passed"], r)
            self.assertEqual(r["version"],"0.45.7.03-r15.0")
            self.assertEqual(r["previous_position_cap"],3)
            self.assertEqual(r["current_position_cap"],5)
            self.assertTrue(r["position_cap_increase_applied"])
            self.assertEqual(r["cycle_count"],14)
            self.assertEqual(r["cycle_pass_percent"],100.0)
            self.assertEqual(r["exposure_review_pass_percent"],100.0)
            self.assertEqual(r["correlation_review_pass_percent"],100.0)
            self.assertTrue(r["next_multi_session_paper_runtime_hardening_allowed"])
    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as td:
            r=run_controlled_5_position_paper_pilot_mega_pack(Path(td)/"missing", Path(td)/"out", True)
            self.assertFalse(r["controlled_5_position_paper_pilot_passed"])
            self.assertIn("SOURCE_R14_9_SCALING_REPORT_MISSING", r["blocker_summary"])
    def test_no_real_orders_no_external_submit(self):
        with tempfile.TemporaryDirectory() as td:
            r=run_controlled_5_position_paper_pilot_mega_pack(self._source(td), Path(td)/"out", True)
            self.assertTrue(r["paper_only"])
            self.assertTrue(r["controlled_5_position_paper_cap_applied"])
            self.assertFalse(r["external_submit_allowed"])
            self.assertFalse(r["paper_close_external_submit_allowed"])
            self.assertFalse(r["real_order_request_created"])
            self.assertFalse(r["real_order_submitted"])
            self.assertFalse(r["live_trading_enabled"])
            self.assertFalse(r["network_used"])
    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"],"PASS")
    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_controlled_5_position_paper_pilot_mega_pack))

if __name__=="__main__": unittest.main()
