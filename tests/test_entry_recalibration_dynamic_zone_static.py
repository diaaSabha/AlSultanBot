import unittest

from tools.audit_entry_recalibration_dynamic_zone import audit


class EntryRecalibrationDynamicZoneStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_no_real_money_tokens_in_runtime(self):
        report = audit()
        failures = [x for x in report["findings"] if x["check"] == "FORBIDDEN_TOKEN_ABSENT" and x["status"] != "PASS"]
        self.assertEqual(failures, [])

    def test_required_scope_present(self):
        report = audit()
        details = {x["detail"] for x in report["findings"] if x["check"] == "REQUIRED_TOKEN" and x["status"] == "PASS"}
        self.assertIn("ENTRY_RECALIBRATION_REVIEW_FOR_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY", details)

    def test_trade_level_pnl_columns_present(self):
        report = audit()
        details = {x["detail"] for x in report["findings"] if x["check"] == "REQUIRED_TOKEN" and x["status"] == "PASS"}
        self.assertIn("exit_rr_realized_pnl_points", details)
        self.assertIn("exit_rr_realized_pnl_r", details)


if __name__ == "__main__":
    unittest.main()
