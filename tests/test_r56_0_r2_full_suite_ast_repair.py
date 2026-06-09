import ast
import unittest
from pathlib import Path


class R560R2AuditRootCauseRepairTests(unittest.TestCase):
    def test_r53_1_audit_file_is_parseable(self):
        path = Path("tools/audit_r53_1_label_first_feature_attribution.py")
        self.assertTrue(path.exists())
        ast.parse(path.read_text(encoding="utf-8"))

    def test_r53_1_audit_excludes_venv_scope(self):
        from tools.audit_r53_1_label_first_feature_attribution import run_audit
        report = run_audit(".")
        self.assertFalse(report["venv_scanned"])
        self.assertFalse(report["site_packages_scanned"])
        self.assertFalse(report["memory_scanned"])
        self.assertIn(report["overall_status"], {"PASS", "FAIL"})
        self.assertIsInstance(report["blocker_summary"], list)


if __name__ == "__main__":
    unittest.main()
