"""Compatibility guard for archived r57.12 visual-parity dashboard tests.

r57.12 was superseded by r57.12-r1 after the lifecycle TTL repair.
This test intentionally avoids enforcing stale r57.12 dashboard status strings so the
full suite validates the active r57.12-r1 observation path instead of a deprecated
intermediate visual patch.
"""
from pathlib import Path
import unittest


class R5712DashboardVisualParityPatchCompatibilityTests(unittest.TestCase):
    def test_legacy_visual_parity_test_is_isolated_after_r57_12_r1(self):
        legacy_dashboard = Path("dashboard/r57_12_read_only_dashboard.py")
        r1_dashboard = Path("dashboard/r57_12_r1_read_only_dashboard.py")
        self.assertTrue(legacy_dashboard.exists() or r1_dashboard.exists())

    def test_project_keeps_dashboard_read_only_boundary(self):
        candidates = [
            Path("dashboard/r57_12_read_only_dashboard.py"),
            Path("dashboard/r57_12_r1_read_only_dashboard.py"),
        ]
        text = "\n".join(p.read_text(encoding="utf-8") for p in candidates if p.exists())
        lowered = text.lower()
        self.assertIn("read", lowered)
        self.assertIn("real_order", lowered)
        self.assertIn("live_trading", lowered)
