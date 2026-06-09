from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.audit_root_runbook_archive_compatibility import run_audit
from tools.repair_project_root_archive_compatibility import repair_project_root_archive_compatibility


class RootRunbookArchiveCompatibilityTests(unittest.TestCase):
    def test_restores_root_compatibility_copies_and_preserves_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "docs" / "project_runbooks_archive"
            archive.mkdir(parents=True)
            (archive / "STEP_R10_2_INSTALL_AND_RUN.md").write_text("step", encoding="utf-8")
            (archive / "RUN_CLEANFULL_v0.45.6.11-r6-r2.ps1").write_text("run", encoding="utf-8")
            (archive / "requirements-professional-exit-rr-review.txt").write_text("req", encoding="utf-8")
            report = repair_project_root_archive_compatibility(
                project_root=root,
                archive_dir=archive,
                output_dir=root / "memory" / "repair",
                progress=False,
            )
            self.assertEqual(report["restored_count"], 3)
            self.assertTrue((root / "STEP_R10_2_INSTALL_AND_RUN.md").exists())
            self.assertTrue((root / "RUN_CLEANFULL_v0.45.6.11-r6-r2.ps1").exists())
            self.assertTrue((root / "requirements-professional-exit-rr-review.txt").exists())
            self.assertTrue((archive / "STEP_R10_2_INSTALL_AND_RUN.md").exists())
            self.assertFalse(report["runtime_dirs_touched"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)


if __name__ == "__main__":
    unittest.main()
