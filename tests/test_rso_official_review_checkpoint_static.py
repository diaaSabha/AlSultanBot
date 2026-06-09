import json
import tempfile
import unittest
from pathlib import Path

from research.rso_official_review_checkpoint_engine import run_rso_official_review_checkpoint
from research.rso_official_review_checkpoint_constants import (
    ARTIFACT_MANIFEST_FILENAME,
    CHECKPOINT_REPORT_FILENAME,
    FINAL_AUDIT_REPORT_FILENAME,
    OFFICIAL_STATUS_MARKER_FILENAME,
    REQUIRED_FINAL_AUDIT_DECISION,
    REQUIRED_RSO_DECISION,
    RSO_REPORT_FILENAME,
)


class TestRSOOfficialReviewCheckpointStatic(unittest.TestCase):
    def test_required_literal_decisions_are_locked(self):
        self.assertEqual(REQUIRED_RSO_DECISION, "RULE_SELECTION_OBJECTIVE_CMAB_FULL_LITERAL_READY_FOR_MULTI_SYMBOL_ROBUSTNESS_REVIEW")
        self.assertEqual(REQUIRED_FINAL_AUDIT_DECISION, "RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT_READY_FOR_REVIEW")

    def test_checkpoint_creates_manifest_and_marker_with_clean_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rso = root / "rso"; final = root / "final"; out = root / "out"
            rso.mkdir(); final.mkdir()
            rso_report = {
                "rule_selection_objective_decision": REQUIRED_RSO_DECISION,
                "blocker_summary": [],
                "selected_rule_trade_count": 10,
                "selected_rule_net_pnl_points": 100.0,
                "selected_rule_net_pnl_r": 5.0,
                "multi_symbol_robustness_passed": True,
            }
            final_report = {
                "rso_final_integrity_decision": REQUIRED_FINAL_AUDIT_DECISION,
                "blocker_summary": [],
                "pnl_reconciliation_passed": True,
                "forward_window_reconciliation_passed": True,
                "time_concentration_passed": True,
                "top_trade_concentration_passed": True,
                "rule_contribution_concentration_passed": True,
                "leakage_column_audit_passed": True,
                "cmab_online_order_integrity_passed": True,
                "monte_carlo_integrity_passed": True,
                "symbol_adjusted_diagnostic_only_passed": True,
            }
            (rso / RSO_REPORT_FILENAME).write_text(json.dumps(rso_report), encoding="utf-8")
            for name in [
                "rule_selection_objective_selected_trades.csv",
                "rule_selection_objective_forward_windows.csv",
                "rule_selection_objective_monte_carlo.csv",
                "rule_selection_objective_rule_fitness_history.csv",
                "rule_selection_objective_symbol_adjusted_selected_trades.csv",
            ]:
                (rso / name).write_text("a,b\n1,2\n", encoding="utf-8")
            (final / FINAL_AUDIT_REPORT_FILENAME).write_text(json.dumps(final_report), encoding="utf-8")
            for name in [
                "rso_final_time_concentration_windows.csv",
                "rso_final_top_trade_contribution.csv",
                "rso_final_rule_contribution.csv",
                "rso_final_leakage_column_audit.csv",
            ]:
                (final / name).write_text("a,b\n1,2\n", encoding="utf-8")
            report = run_rso_official_review_checkpoint(str(rso), str(final), str(out), overwrite=True)
            self.assertEqual(report["rso_official_checkpoint_decision"], "RSO_OFFICIAL_REVIEW_CHECKPOINT_READY_FOR_REVIEW")
            self.assertTrue((out / ARTIFACT_MANIFEST_FILENAME).exists())
            self.assertTrue((out / CHECKPOINT_REPORT_FILENAME).exists())
            self.assertTrue((out / OFFICIAL_STATUS_MARKER_FILENAME).exists())

    def test_checkpoint_blocks_source_with_blockers(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rso = root / "rso"; final = root / "final"; out = root / "out"
            rso.mkdir(); final.mkdir()
            (rso / RSO_REPORT_FILENAME).write_text(json.dumps({"rule_selection_objective_decision": REQUIRED_RSO_DECISION, "blocker_summary": ["X"]}), encoding="utf-8")
            (final / FINAL_AUDIT_REPORT_FILENAME).write_text(json.dumps({"rso_final_integrity_decision": REQUIRED_FINAL_AUDIT_DECISION, "blocker_summary": []}), encoding="utf-8")
            report = run_rso_official_review_checkpoint(str(rso), str(final), str(out), overwrite=True)
            self.assertEqual(report["rso_official_checkpoint_decision"], "RSO_OFFICIAL_REVIEW_CHECKPOINT_HELD_FOR_REPAIR")
            self.assertIn("SOURCE_RSO_BLOCKERS_PRESENT", report["blocker_summary"])

    def test_engine_source_contains_no_execution_activation(self):
        text = Path("research/rso_official_review_checkpoint_engine.py").read_text(encoding="utf-8")
        self.assertIn("No Real Money Execution", text)
        self.assertNotIn("create_" "order(", text)
        self.assertNotIn("submit_order(", text)


if __name__ == "__main__":
    unittest.main()
