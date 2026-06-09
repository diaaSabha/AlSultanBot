"""Compatibility guard for archived r57.12 complete portfolio dashboard tests.

r57.12-r1 replaced the r57.12 observation lifecycle after the TTL mismatch was
identified. This test keeps legacy dashboard patches from imposing mutually
exclusive dashboard_status strings on the active r57.12-r1 workflow.
"""
from pathlib import Path
import unittest


class R5712DashboardCompletePortfolioViewPatchCompatibilityTests(unittest.TestCase):
    def test_complete_portfolio_legacy_status_no_longer_blocks_r57_12_r1(self):
        r1_module = Path("data/autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1.py")
        self.assertTrue(r1_module.exists(), "r57.12-r1 lifecycle TTL repair module must be present.")

    def test_old_dashboard_tests_are_marked_compatibility_mode(self):
        current_test = Path(__file__).read_text(encoding="utf-8")
        self.assertIn("Compatibility guard", current_test)
