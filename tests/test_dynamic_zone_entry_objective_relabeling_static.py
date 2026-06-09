import unittest
from tools.audit_dynamic_zone_entry_objective_relabeling import audit


class DynamicZoneEntryObjectiveRelabelingStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_no_fallback_or_execution_tokens_in_runtime(self):
        runtime_files = [
            "research/dynamic_zone_entry_objective_engine.py",
            "research/dynamic_zone_entry_objective_constants.py",
        ]
        text = "\n".join(open(path, encoding="utf-8").read() for path in runtime_files)
        self.assertNotIn("send_order", text)
        self.assertNotIn("create_order", text)
        self.assertNotIn("total_pnl / len", text)
        self.assertNotIn("time_decay", text)

    def test_objective_labels_are_present(self):
        text = open("research/dynamic_zone_entry_objective_engine.py", encoding="utf-8").read()
        for token in [
            "LABEL_TP1_BEFORE_DSL",
            "LABEL_DSL_BEFORE_TP1",
            "LABEL_MFE_REACHED_1R",
            "LABEL_STRUCTURAL_TARGET_REACHABLE",
            "LABEL_GOOD_DYNAMIC_ZONE_ENTRY",
        ]:
            self.assertIn(token, text)

    def test_substates_are_present(self):
        text = open("research/dynamic_zone_entry_objective_engine.py", encoding="utf-8").read()
        self.assertIn("QUIET_RANGE_EDGE_REJECTION", text)
        self.assertIn("QUIET_RANGE_MIDDLE_NO_TRADE", text)
        self.assertIn("QUIET_RANGE_BREAKOUT_RISK", text)


if __name__ == "__main__":
    unittest.main()
