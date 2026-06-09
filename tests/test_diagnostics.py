import unittest

from monitoring.diagnostics import run_diagnostics


class TestDiagnostics(unittest.TestCase):
    def test_diagnostics_pass(self):
        result = run_diagnostics()
        self.assertEqual(result["overall_status"], "PASS")
        self.assertEqual(result["version"], "0.45.4.2")
