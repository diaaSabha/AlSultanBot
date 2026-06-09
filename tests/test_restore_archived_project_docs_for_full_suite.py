import tempfile
import unittest
from pathlib import Path

from tools import restore_archived_project_docs_for_full_suite as restore


class ArchiveDocsRestoreTests(unittest.TestCase):

    def test_restores_missing_file_from_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "_archive_project_docs" / "old"
            archive.mkdir(parents=True)
            src = archive / "STEP_R13_INSTALL_AND_RUN.md"
            src.write_text("archived doc", encoding="utf-8")

            records = restore.restore_files(
                root=root,
                archive=root / "_archive_project_docs",
                filenames=["STEP_R13_INSTALL_AND_RUN.md"],
                apply=True,
                overwrite=False,
            )

            self.assertEqual(records[0].status, "RESTORED")
            self.assertTrue((root / "STEP_R13_INSTALL_AND_RUN.md").exists())
            self.assertEqual((root / "STEP_R13_INSTALL_AND_RUN.md").read_text(encoding="utf-8"), "archived doc")

    def test_skips_existing_without_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "_archive_project_docs"
            archive.mkdir()
            (archive / "STEP_R13_INSTALL_AND_RUN.md").write_text("archived", encoding="utf-8")
            (root / "STEP_R13_INSTALL_AND_RUN.md").write_text("current", encoding="utf-8")

            records = restore.restore_files(
                root=root,
                archive=archive,
                filenames=["STEP_R13_INSTALL_AND_RUN.md"],
                apply=True,
                overwrite=False,
            )

            self.assertEqual(records[0].status, "SKIPPED_EXISTS")
            self.assertEqual((root / "STEP_R13_INSTALL_AND_RUN.md").read_text(encoding="utf-8"), "current")

    def test_missing_archive_source_is_held(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "_archive_project_docs"
            archive.mkdir()

            records = restore.restore_files(
                root=root,
                archive=archive,
                filenames=["STEP_R10_2_INSTALL_AND_RUN.md"],
                apply=False,
                overwrite=False,
            )
            report = restore.build_report(records, False, archive, ["STEP_R10_2_INSTALL_AND_RUN.md"])

            self.assertEqual(records[0].status, "MISSING_IN_ARCHIVE")
            self.assertEqual(report["overall_status"], "HELD_MISSING_ARCHIVE_FILES")

    def test_safety_flags_are_all_false(self):
        flags = restore.SafetyFlags()
        self.assertFalse(flags.runtime_logic_changed)
        self.assertFalse(flags.strategy_logic_changed)
        self.assertFalse(flags.exit_engine_changed)
        self.assertFalse(flags.network_used)
        self.assertFalse(flags.order_endpoint_used)
        self.assertFalse(flags.real_order_submitted)
        self.assertFalse(flags.live_trading)


if __name__ == "__main__":
    unittest.main()
