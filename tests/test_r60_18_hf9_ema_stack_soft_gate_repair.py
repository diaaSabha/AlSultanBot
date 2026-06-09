import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.apply_r60_18_hf9_ema_stack_soft_gate_repair import (
    apply_patch,
    find_candidate_files,
    patch_text,
)
from tools.audit_r60_18_hf9_ema_stack_soft_gate_repair import run_audit


class R6018HF9EmaStackSoftGateRepairTests(unittest.TestCase):
    def test_patch_text_moves_hard_append_to_soft_append(self):
        source = """
entry_hard_block_codes = []
entry_soft_block_codes = []
entry_hard_block_codes.append("TRUE_EMA_STACK_NOT_BULLISH")
"""
        patched, changed, replacements = patch_text(source)
        self.assertGreater(changed, 0)
        self.assertIn(
            'entry_soft_block_codes.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")',
            patched,
        )
        self.assertIn("HF9_TRUE_EMA_STACK_5M_SOFT_GATE_REPAIR_APPLIED", patched)
        self.assertTrue(replacements)

    def test_find_candidate_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data = root / "data"
            data.mkdir()
            target = data / "institutional_entry_refinement_r60_4_r2.py"
            target.write_text(
                'entry_hard_block_codes = []\n'
                'entry_hard_block_codes.append("TRUE_EMA_STACK_NOT_BULLISH")\n',
                encoding="utf-8",
            )
            found = find_candidate_files(root)
            self.assertEqual(found, [target])

    def test_apply_patch_writes_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data = root / "data"
            mem = root / "memory" / "institutional_runner_v2"
            data.mkdir()
            target = data / "institutional_entry_refinement_r60_4_r2.py"
            target.write_text(
                'entry_soft_block_codes = []\n'
                'entry_hard_block_codes = []\n'
                'entry_hard_block_codes.append("TRUE_EMA_STACK_NOT_BULLISH")\n',
                encoding="utf-8",
            )
            with mock.patch(
                "tools.apply_r60_18_hf9_ema_stack_soft_gate_repair.REPORT_PATH",
                mem / "r60_18_hf9_ema_stack_soft_gate_repair_report.json",
            ):
                report = apply_patch(root)
            self.assertEqual(report["patched_file_count"], 1)
            self.assertIn(
                "TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING",
                target.read_text(encoding="utf-8"),
            )

    def test_audit_passes_after_real_patch(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)


if __name__ == "__main__":
    unittest.main()
