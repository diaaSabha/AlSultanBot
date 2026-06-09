import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.apply_r60_18_hf9b_soft_variable_fix import BAD_LINE, GOOD_LINE, apply_patch
from tools.audit_r60_18_hf9b_soft_variable_fix import run_audit


class R6018HF9BSoftVariableFixTests(unittest.TestCase):
    def test_apply_patch_replaces_wrong_soft_variable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "data" / "institutional_entry_refinement_r60_4_r2.py"
            report = root / "memory" / "institutional_runner_v2" / "report.json"
            target.parent.mkdir(parents=True)
            target.write_text(
                "soft = []\n"
                "hard = []\n"
                f"{BAD_LINE}\n",
                encoding="utf-8",
            )
            with mock.patch("tools.apply_r60_18_hf9b_soft_variable_fix.TARGET", target), \
                 mock.patch("tools.apply_r60_18_hf9b_soft_variable_fix.REPORT_PATH", report):
                result = apply_patch()
            text = target.read_text(encoding="utf-8")
            self.assertNotIn(BAD_LINE, text)
            self.assertIn(GOOD_LINE, text)
            self.assertTrue(result["good_line_present"])
            self.assertFalse(result["bad_line_remaining"])

    def test_audit_callable(self):
        report = run_audit()
        self.assertIn("overall_status", report)


if __name__ == "__main__":
    unittest.main()
