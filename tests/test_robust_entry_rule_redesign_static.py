import unittest
from tools.audit_robust_entry_rule_redesign import audit


class RobustEntryRuleRedesignStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_no_forbidden_runtime_tokens(self):
        report = audit()
        failures = [f for f in report["findings"] if f["check"] == "FORBIDDEN_RUNTIME_TOKEN_ABSENT" and f["status"] != "PASS"]
        self.assertEqual(failures, [])

    def test_design_scope_present(self):
        report = audit()
        details = {f["detail"] for f in report["findings"] if f["status"] == "PASS"}
        self.assertIn("ROBUST_ENTRY_RULE_REDESIGN_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY", details)

    def test_forward_revalidation_required_token_present(self):
        report = audit()
        details = {f["detail"] for f in report["findings"] if f["status"] == "PASS"}
        self.assertIn("ROBUST_ENTRY_RULE_REDESIGN_READY_FOR_FORWARD_REVALIDATION", details)


if __name__ == "__main__":
    unittest.main()
