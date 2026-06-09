import unittest

from tools.audit_clean_full_project import run_audit


class TestAuditCleanFullProject(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)
