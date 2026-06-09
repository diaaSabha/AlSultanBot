import tempfile
import unittest
from pathlib import Path

from tools import restore_requirements_and_r59_legacy_api_compat as fs2


class R6014FS2CompatibilityTests(unittest.TestCase):

    def test_restore_requirements_creates_placeholder_when_archive_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "_archive_project_docs").mkdir()
            records = fs2.restore_requirements(root, apply=True, allow_placeholder=True)
            target = root / "requirements-professional-exit-rr-review.txt"
            self.assertTrue(target.exists())
            self.assertTrue(any(r.status == "PLACEHOLDER_CREATED" for r in records))

    def test_restore_requirements_from_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "_archive_project_docs"
            archive.mkdir()
            src = archive / "requirements-professional-exit-rr-review.txt"
            src.write_text("# archived\n", encoding="utf-8")
            records = fs2.restore_requirements(root, apply=True, allow_placeholder=False)
            self.assertTrue((root / "requirements-professional-exit-rr-review.txt").exists())
            self.assertTrue(any(r.status == "RESTORED" for r in records))

    def test_patch_module_adds_compat_marker(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "adaptive_edge_router_r59_0.py"
            p.write_text("# original\n", encoding="utf-8")
            rec = fs2.patch_module(p, "adaptive_edge_router", apply=True)
            text = p.read_text(encoding="utf-8")
            self.assertEqual(rec.status, "PATCHED")
            self.assertIn(fs2.COMPAT_MARKER_START, text)
            self.assertIn("class AdaptiveEdgeRouterR590", text)
            self.assertIn("def route_edges", text)

    def test_second_patch_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dynamic_regime_detector_r59_0.py"
            p.write_text("# original\n", encoding="utf-8")
            first = fs2.patch_module(p, "dynamic_regime_detector", apply=True)
            second = fs2.patch_module(p, "dynamic_regime_detector", apply=True)
            self.assertEqual(first.status, "PATCHED")
            self.assertEqual(second.status, "SKIPPED_ALREADY_PATCHED")

    def test_safety_flags(self):
        flags = fs2.SafetyFlags()
        self.assertTrue(flags.legacy_api_compat_only)
        self.assertFalse(flags.r60_14_runtime_logic_changed)
        self.assertFalse(flags.exit_engine_changed)
        self.assertFalse(flags.entry_engine_changed)
        self.assertFalse(flags.network_used)
        self.assertFalse(flags.order_endpoint_used)
        self.assertFalse(flags.real_order_submitted)
        self.assertFalse(flags.live_trading)


if __name__ == "__main__":
    unittest.main()
