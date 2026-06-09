import json, tempfile, unittest
from pathlib import Path
from research.extended_paper_pilot_scaling_mega_pack import run_extended_paper_pilot_scaling_mega_pack, run_default_extended_paper_pilot_scaling_mega_pack
from tools.audit_step_r14_9_extended_paper_pilot_scaling import run_audit

class ExtendedPaperPilotScalingMegaPackTests(unittest.TestCase):
    def _source(self, root):
        p=Path(root)/"src"; p.mkdir()
        (p/"paper_pilot_continuation_review_controlled_cycle_scaling_readiness_report.json").write_text(json.dumps({"paper_pilot_continuation_decision":"PAPER_PILOT_CONTINUATION_READY_FOR_CONTROLLED_EXTENDED_CYCLE_WINDOW_REVIEW","source_cycle_pass_percent":100.0}), encoding="utf-8")
        return p
    def test_scaling_mega_pack_passes_with_r14_8_source(self):
        with tempfile.TemporaryDirectory() as td:
            r=run_extended_paper_pilot_scaling_mega_pack(self._source(td), Path(td)/"out", True)
            self.assertTrue(r["extended_paper_pilot_scaling_passed"], r)
            self.assertEqual(r["version"],"0.45.7.02-r14.9-r1")
            self.assertEqual(r["step_name"],"Extended Paper Pilot Scaling Mega-Pack / STEP_NAME Repair")
            self.assertEqual(r["fourteen_cycle_observation_count"],14)
            self.assertEqual(r["fourteen_cycle_pass_percent"],100.0)
            self.assertEqual(r["current_position_cap"],3)
            self.assertEqual(r["next_position_cap_candidate"],5)
            self.assertFalse(r["next_position_expansion_apply_allowed"])
    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as td:
            r=run_extended_paper_pilot_scaling_mega_pack(Path(td)/"missing", Path(td)/"out", True)
            self.assertFalse(r["extended_paper_pilot_scaling_passed"])
            self.assertIn("SOURCE_R14_8_CONTINUATION_REPORT_MISSING", r["blocker_summary"])
    def test_no_position_expansion_no_real_orders(self):
        with tempfile.TemporaryDirectory() as td:
            r=run_extended_paper_pilot_scaling_mega_pack(self._source(td), Path(td)/"out", True)
            self.assertTrue(r["no_position_expansion_applied"])
            self.assertFalse(r["paper_position_count_expanded"])
            self.assertFalse(r["paper_position_cap_changed"])
            self.assertFalse(r["real_order_request_created"])
            self.assertFalse(r["real_order_submitted"])
            self.assertFalse(r["live_trading_enabled"])
            self.assertFalse(r["network_used"])
    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"],"PASS")
    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_extended_paper_pilot_scaling_mega_pack))

if __name__=="__main__": unittest.main()
