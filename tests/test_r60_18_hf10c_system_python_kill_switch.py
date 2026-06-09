import unittest
from tools.audit_r60_18_hf10c_system_python_kill_switch import run_audit

class R6018HF10CSystemPythonKillSwitchTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

if __name__ == "__main__":
    unittest.main()
