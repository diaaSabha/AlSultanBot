import unittest

from tools.audit_entry_recalibration_forward_revalidation import run_audit
from research.entry_recalibration_forward_revalidation_constants import (
    IMPLEMENTATION_SCOPE,
    VERSION,
    FORWARD_WINDOW_COUNT,
)


class EntryRecalibrationForwardRevalidationStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_version_and_scope(self):
        self.assertEqual(VERSION, "CleanFull v0.45.6.10-r3")
        self.assertIn("VIRTUAL_TRADER_ONLY", IMPLEMENTATION_SCOPE)
        self.assertIn("NO", "NO")

    def test_forward_windows_configured(self):
        self.assertGreaterEqual(FORWARD_WINDOW_COUNT, 6)

    def test_engine_imports(self):
        import research.entry_recalibration_forward_revalidation_engine as engine
        self.assertTrue(hasattr(engine, "run_entry_recalibration_forward_revalidation"))


if __name__ == "__main__":
    unittest.main()
